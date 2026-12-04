
import pytest

from document_agent.csv_reader import CSVReader


def test_read_valid_csv(tmp_path):
    csv_file = tmp_path / "employees.csv"

    csv_file.write_text(
        "id,name\n001,Asha\n002,Ravi",
        encoding="utf-8",
    )

    reader = CSVReader()
    result = reader.read(csv_file)

    assert len(result) == 2
    assert result[0]["name"] == "Asha"
    assert result[1]["name"] == "Ravi"


def test_csv_preserves_leading_zeros(tmp_path):
    csv_file = tmp_path / "employees.csv"

    csv_file.write_text(
        "id,name\n001,Asha",
        encoding="utf-8",
    )

    reader = CSVReader()
    result = reader.read(csv_file)

    # CSV values remain strings, preserving leading zeros.
    assert result[0]["id"] == "001"


def test_empty_csv_raises_error(tmp_path):
    csv_file = tmp_path / "empty.csv"
    csv_file.write_text("", encoding="utf-8")

    reader = CSVReader()

    with pytest.raises(
        ValueError,
        match="CSV file is empty or has no header",
    ):
        reader.read(csv_file)


def test_duplicate_headers_raise_error(tmp_path):
    csv_file = tmp_path / "duplicate.csv"

    csv_file.write_text(
        "id,name,name\n001,Asha,Ravi",
        encoding="utf-8",
    )

    reader = CSVReader()

    with pytest.raises(
        ValueError,
        match="duplicate column names",
    ):
        reader.read(csv_file)


def test_wrong_number_of_columns_raises_error(tmp_path):
    csv_file = tmp_path / "invalid.csv"

    csv_file.write_text(
        "id,name\n001,Asha,Extra",
        encoding="utf-8",
    )

    reader = CSVReader()

    with pytest.raises(
        ValueError,
        match="Invalid number of columns",
    ):
        reader.read(csv_file)


def test_empty_column_name_raises_error(tmp_path):
    csv_file = tmp_path / "empty_header.csv"

    csv_file.write_text(
        "id, ,name\n001,abc,Asha",
        encoding="utf-8",
    )

    reader = CSVReader()

    with pytest.raises(
        ValueError,
        match="empty column name",
    ):
        reader.read(csv_file)


def test_headers_are_stripped(tmp_path):
    csv_file = tmp_path / "spaces.csv"

    csv_file.write_text(
        " id , name \n001,Asha",
        encoding="utf-8",
    )

    reader = CSVReader()
    result = reader.read(csv_file)

    assert result[0] == {
        "id": "001",
        "name": "Asha",
    }
