import unittest
import tempfile
import shutil
from pathlib import Path
from organizer import (
    organize_folder, preview_items, undo_last, undo_session,
    get_category, get_date_category, get_size_category, get_file_hash
)


class TestOrganizer(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_get_category(self):
        self.assertEqual(get_category(Path("photo.jpg")), "Images")
        self.assertEqual(get_category(Path("doc.pdf")), "Documents")
        self.assertEqual(get_category(Path("script.py")), "Code")
        self.assertEqual(get_category(Path("app.exe")), "Executables")
        self.assertEqual(get_category(Path("unknown.xyz123")), "Others")

    def test_date_and_size_category(self):
        file_path = self.test_dir / "sample.txt"
        file_path.write_text("hello world" * 100)
        self.assertTrue(get_date_category(file_path) != "Unknown_Date")
        self.assertEqual(get_size_category(file_path), "Small (Under 1MB)")

    def test_hash_and_duplicates(self):
        f1 = self.test_dir / "file1.txt"
        f2 = self.test_dir / "file2.txt"
        f1.write_text("duplicate content")
        f2.write_text("duplicate content")

        h1 = get_file_hash(f1)
        h2 = get_file_hash(f2)
        self.assertEqual(h1, h2)

        previews = preview_items(str(self.test_dir))
        self.assertEqual(len(previews), 2)
        self.assertTrue(any(p["is_duplicate"] for p in previews))

    def test_organize_flat_category_mode(self):
        (self.test_dir / "test1.jpg").write_text("img")
        (self.test_dir / "test2.pdf").write_text("pdf")

        res = organize_folder(str(self.test_dir), recursive=False, mode="category")
        self.assertTrue(res["success"])
        self.assertEqual(len(res["moved"]), 2)
        self.assertTrue((self.test_dir / "Images" / "test1.jpg").exists())

    def test_organize_size_mode(self):
        (self.test_dir / "small.txt").write_text("abc")
        res = organize_folder(str(self.test_dir), recursive=False, mode="size")
        self.assertTrue(res["success"])
        self.assertTrue((self.test_dir / "Small (Under 1MB)" / "small.txt").exists())

    def test_organize_selected_files_only(self):
        f1 = self.test_dir / "keep.jpg"
        f2 = self.test_dir / "skip.pdf"
        f1.write_text("keep")
        f2.write_text("skip")

        res = organize_folder(str(self.test_dir), recursive=False, mode="category", selected_files=["keep.jpg"])
        self.assertTrue(res["success"])
        self.assertEqual(len(res["moved"]), 1)
        self.assertTrue((self.test_dir / "Images" / "keep.jpg").exists())
        self.assertTrue((self.test_dir / "skip.pdf").exists())

    def test_undo_session(self):
        (self.test_dir / "photo.png").write_text("data")
        res = organize_folder(str(self.test_dir), recursive=False)
        self.assertTrue(res["success"])

        undo_res = undo_last(str(self.test_dir))
        self.assertTrue(undo_res["success"])
        self.assertTrue((self.test_dir / "photo.png").exists())


if __name__ == "__main__":
    unittest.main()
