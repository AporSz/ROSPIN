"""EUMETSAT Data Store access and MSG/SEVIRI product diagnostics."""

from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO, ContextManager

import eumdac
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_COLLECTION = "EO:EUM:DAT:MSG:HRSEVIRI"
DEFAULT_START = "2024-05-10T18:00:00Z"
DEFAULT_END = "2024-05-10T19:00:00Z"
EXPECTED_CHANNELS = ("IR_108", "VIS006")


def _utc_datetime(value: datetime | str, label: str) -> datetime:
    if isinstance(value, str):
        normalized = value.replace("Z", "+00:00")
        try:
            value = datetime.fromisoformat(normalized)
        except ValueError as exc:
            raise ValueError(f"{label} is not a valid ISO-8601 datetime") from exc
    if value.tzinfo is None:
        raise ValueError(f"{label} must include a timezone")
    return value.astimezone(timezone.utc)


def load_credentials(env_path: str | Path | None = None) -> tuple[str, str]:
    """Load current OAuth2 environment keys, falling back to legacy key names."""
    dotenv_path = Path(env_path) if env_path else PROJECT_ROOT / ".env"
    load_dotenv(dotenv_path=dotenv_path, override=True)

    user = os.getenv("EUMDAC_USER")
    password = os.getenv("EUMDAC_PW")
    if user and password:
        return user, password

    consumer_key = os.getenv("EUMETSAT_CONSUMER_KEY")
    consumer_secret = os.getenv("EUMETSAT_CONSUMER_SECRET")
    if consumer_key and consumer_secret:
        return consumer_key, consumer_secret

    raise RuntimeError(
        "EUMETSAT credentials are missing. Set EUMDAC_USER and EUMDAC_PW "
        "(preferred), or EUMETSAT_CONSUMER_KEY and "
        "EUMETSAT_CONSUMER_SECRET, in .env."
    )


def create_datastore() -> Any:
    """Create an authenticated EUMETSAT Data Store client."""
    credentials = load_credentials()
    token = eumdac.AccessToken(credentials)
    return eumdac.DataStore(token)


def test_connection() -> bool:
    """Verify authentication by requesting the configured test collection."""
    datastore = create_datastore()
    datastore.get_collection(DEFAULT_COLLECTION)
    return True


def search_products(
    collection_id: str,
    start: datetime | str,
    end: datetime | str,
    *,
    datastore: Any | None = None,
) -> list[Any]:
    """Return all products in a collection matching a UTC time interval."""
    start_utc = _utc_datetime(start, "start")
    end_utc = _utc_datetime(end, "end")
    if end_utc < start_utc:
        raise ValueError("end must not be earlier than start")
    client = datastore or create_datastore()
    collection = client.get_collection(collection_id)
    return list(collection.search(dtstart=start_utc, dtend=end_utc))


def _product_filename(product: Any) -> str:
    for attribute in ("name", "uid", "product_id"):
        value = getattr(product, attribute, None)
        if value:
            candidate = str(value)
            break
    else:
        candidate = str(product)
    candidate = candidate.replace("\\", "/").rsplit("/", 1)[-1]
    candidate = re.sub(r"[^A-Za-z0-9._-]+", "_", candidate).strip("._")
    if not candidate:
        raise ValueError("EUMETSAT product has no usable filename or identifier")
    if "." not in candidate:
        candidate += ".dat"
    return candidate


def _open_product_stream(product: Any) -> ContextManager[BinaryIO]:
    opener = getattr(product, "open", None)
    if not callable(opener):
        raise TypeError("EUMETSAT product does not expose an open() method")
    return opener()


def _safe_extract_zip(archive_path: Path, destination: Path) -> list[Path]:
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    extracted: list[Path] = []
    with zipfile.ZipFile(archive_path) as archive:
        for member in archive.infolist():
            member_path = PurePosixPath(member.filename)
            if member_path.is_absolute() or ".." in member_path.parts:
                raise ValueError(
                    f"Refusing unsafe path in EUMETSAT zip archive: {member.filename!r}"
                )
            target = (destination / Path(*member_path.parts)).resolve()
            if target != root and root not in target.parents:
                raise ValueError(
                    f"Refusing unsafe path in EUMETSAT zip archive: {member.filename!r}"
                )
            if member.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as source, target.open("wb") as output:
                shutil.copyfileobj(source, output)
            extracted.append(target)
    return extracted


def download_product(product: Any, output_dir: str | Path) -> list[Path]:
    """Download a single product and unpack its contents if it is a ZIP bundle."""
    directory = Path(output_dir)
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / _product_filename(product)
    temporary = destination.with_name(destination.name + ".part")
    try:
        with _open_product_stream(product) as source:
            response_name = getattr(source, "name", None)
            if response_name:
                response_basename = Path(str(response_name).replace("\\", "/")).name
                if response_basename and response_basename not in {".", ".."}:
                    destination = directory / re.sub(
                        r"[^A-Za-z0-9._-]+", "_", response_basename
                    )
                    temporary = destination.with_name(destination.name + ".part")
            with temporary.open("wb") as output:
                shutil.copyfileobj(source, output)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)

    if zipfile.is_zipfile(destination):
        if destination.suffix.lower() != ".zip":
            archive_destination = destination.with_suffix(".zip")
            if archive_destination.exists():
                raise FileExistsError(
                    f"Refusing to overwrite existing archive {archive_destination}"
                )
            destination.replace(archive_destination)
            destination = archive_destination
        extracted = _safe_extract_zip(
            destination,
            directory / f"{destination.stem}_contents",
        )
        return [destination, *extracted]
    return [destination]


def download_window(
    collection_id: str,
    start: datetime,
    end: datetime,
    output_dir: str | Path,
) -> list[Path]:
    """Download all products matching a collection time window."""
    products = search_products(collection_id, start, end)
    downloaded: list[Path] = []
    for product in products:
        downloaded.extend(download_product(product, output_dir))
    return downloaded


def _inspect_with_satpy(paths: list[Path]) -> bool:
    candidate_files = [
        path
        for path in paths
        if path.is_file()
        and path.suffix.lower() not in {".zip", ".xml", ".txt"}
        and not zipfile.is_zipfile(path)
    ]
    if not candidate_files:
        print("Satpy: no candidate data files to inspect.")
        return False

    try:
        from satpy import Scene
    except ImportError as exc:
        print(f"Satpy inspection unavailable: {exc}")
        return False

    reader_candidates = ("seviri_l1b_native", "seviri_l1b_hrit")
    for reader in reader_candidates:
        try:
            scene = Scene(
                filenames=[str(path) for path in candidate_files],
                reader=reader,
            )
            available = list(scene.available_dataset_names())
            print(f"Satpy reader: {reader}")
            print(
                "Available channels: "
                + (", ".join(str(channel) for channel in available) or "(none)")
            )
            for channel in EXPECTED_CHANNELS:
                print(f"  {channel}: {'available' if channel in available else 'not found'}")

            requested = [channel for channel in EXPECTED_CHANNELS if channel in available]
            if requested:
                scene.load(requested)
                for channel in requested:
                    data = scene[channel]
                    print(
                        f"  {channel}: dimensions={dict(data.sizes)}, "
                        f"dtype={data.dtype}"
                    )
            return True
        except Exception as exc:
            print(f"Satpy reader {reader} could not inspect product: {exc}")
    return False


def _inspect_with_xarray(paths: list[Path]) -> bool:
    import xarray as xr

    candidates = [
        path
        for path in paths
        if path.is_file() and path.suffix.lower() in {".nc", ".nc4", ".netcdf"}
    ]
    if not candidates:
        print("xarray: no NetCDF files found in the downloaded product.")
        return False

    inspected = False
    for path in candidates:
        print(f"xarray file: {path.name}")
        try:
            with xr.open_dataset(path, engine="h5netcdf") as dataset:
                inspected = True
                print(f"  dimensions: {dict(dataset.sizes)}")
                for channel in EXPECTED_CHANNELS:
                    if channel in dataset:
                        variable = dataset[channel]
                        print(
                            f"  {channel}: available; dimensions={variable.dims}, "
                            f"shape={variable.shape}, dtype={variable.dtype}"
                        )
                    else:
                        print(f"  {channel}: not found")
                print(
                    "  data variables: "
                    + (", ".join(dataset.data_vars) or "(none)")
                )
        except Exception as exc:
            print(f"  xarray could not open this file: {exc}")
    return inspected


def inspect_product(paths: list[Path]) -> None:
    files = sorted(path for path in paths if path.is_file())
    print("\nDownloaded file extensions:")
    if files:
        extension_counts: dict[str, int] = {}
        for path in files:
            extension = path.suffix.lower() or "(no extension)"
            extension_counts[extension] = extension_counts.get(extension, 0) + 1
        for extension, count in sorted(extension_counts.items()):
            print(f"  {extension}: {count}")
        print("Downloaded files:")
        for path in files:
            print(f"  {path.relative_to(PROJECT_ROOT) if path.is_relative_to(PROJECT_ROOT) else path}")
    else:
        print("  (none)")

    print("\nChannel and array inspection:")
    satpy_ok = _inspect_with_satpy(files)
    xarray_ok = _inspect_with_xarray(files)
    if not satpy_ok and not xarray_ok:
        print(
            "No dataset reader could inspect the downloaded product. "
            "The archive and extracted file extensions above identify its format."
        )


def run_diagnostic(
    collection_id: str,
    start: datetime | str,
    end: datetime | str,
    output_dir: str | Path,
) -> list[Path]:
    start_utc = _utc_datetime(start, "start")
    end_utc = _utc_datetime(end, "end")
    if end_utc < start_utc:
        raise ValueError("end must not be earlier than start")

    load_credentials()
    credential_source = (
        "EUMDAC_USER/EUMDAC_PW"
        if os.getenv("EUMDAC_USER") and os.getenv("EUMDAC_PW")
        else "EUMETSAT_CONSUMER_KEY/EUMETSAT_CONSUMER_SECRET"
    )
    print(f"EUMETSAT collection: {collection_id}")
    print(f"Time window (UTC): {start_utc.isoformat()} to {end_utc.isoformat()}")
    print(f"Credential variable pair: {credential_source} (values withheld)")
    datastore = create_datastore()
    products = search_products(
        collection_id,
        start_utc,
        end_utc,
        datastore=datastore,
    )
    print(f"Matching products found: {len(products)}")
    if not products:
        print("No products matched the requested time window; nothing downloaded.")
        return []

    product = products[0]
    print(f"Selected first product: {_product_filename(product)}")
    downloaded_paths = download_product(product, output_dir)
    inspect_product(downloaded_paths)
    print(f"\nFull diagnostic summary complete. Files retained in: {output_dir}")
    return downloaded_paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Query and inspect a single EUMETSAT MSG/SEVIRI product."
    )
    parser.add_argument("--collection", default=DEFAULT_COLLECTION)
    parser.add_argument("--start", default=DEFAULT_START)
    parser.add_argument("--end", default=DEFAULT_END)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=PROJECT_ROOT / "data" / "raw_tmp",
    )
    args = parser.parse_args(argv)
    try:
        run_diagnostic(
            args.collection,
            args.start,
            args.end,
            args.output_dir,
        )
    except Exception as exc:
        print(f"EUMETSAT diagnostic failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
