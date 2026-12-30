import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "packaging"))

from write_version_info import render, version_tuple, write


def test_version_tuple_pads_to_four_parts():
    assert version_tuple("0.1.0") == (0, 1, 0, 0)
    assert version_tuple("1.2") == (1, 2, 0, 0)


def test_version_resource_names_the_publisher_and_product():
    text = render("0.2.3")
    assert "CompanyName', 'NAA76b'" in text
    assert "ProductName', 'Slide Capture'" in text
    assert "FileDescription', 'Slide Capture'" in text
    assert "OriginalFilename', 'SlideCapture.exe'" in text
    assert "filevers=(0, 2, 3, 0)" in text
    assert "FileVersion', '0.2.3.0'" in text


def test_write_version_info(tmp_path: Path):
    target = tmp_path / "file_version_info.txt"
    write(target, "0.1.0")
    assert "NAA76b" in target.read_text(encoding="utf-8")
