
from pathlib import Path
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

data_dir = Path("data")

source = data_dir / "deliveries.csv"
destination = data_dir / "deliveries.parquet"

writer = None
total_rows = 0

try:
    for chunk in pd.read_csv(
        source,
        chunksize=200000,
        dtype={"season": str}
    ):
        table = pa.Table.from_pandas(
            chunk,
            preserve_index=False
        )

        if writer is None:
            writer = pq.ParquetWriter(
                destination,
                table.schema,
                compression="zstd"
            )
        else:
            table = table.cast(writer.schema)

        writer.write_table(table)
        total_rows += len(chunk)

        print(f"Converted rows: {total_rows:,}")

finally:
    if writer is not None:
        writer.close()

print("\nConversion completed!")
print("Total rows:", total_rows)

for file in [source, destination]:
    size = file.stat().st_size / (1024 * 1024)
    print(f"{file.name}: {size:.2f} MB")
