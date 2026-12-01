
import csv
from pathlib import Path


class CSVReader:

    def read(self, file_path: Path) -> list[dict[str, str]]:
        rows = []

        with file_path.open(
            "r",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            reader = csv.reader(file, strict=True)

            headers = next(reader, None)

            if not headers:
                raise ValueError("CSV file is empty or has no header.")
            headers=[header.strip() for header in headers]

            if any(not header for header in headers):
                raise ValueError("CSV contains an empty column name.")

            if len(headers) != len(set(headers)):
                raise ValueError("CSV contains duplicate column names.")

            for line_number, values in enumerate(reader, start=2):            #enumerate is used to keep track of row number

                if not values:
                    continue

                if len(values) != len(headers):
                    raise ValueError(
                        f"Invalid number of columns at line {line_number}. "
                        f"Expected {len(headers)}, got {len(values)}."
                    )

                row = dict(zip(headers, values))
                rows.append(row)

        return rows
