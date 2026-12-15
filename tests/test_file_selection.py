import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import main
from schemas import ExtractedData


class FileSelectionTests(unittest.TestCase):
    def test_picker_filters_supported_formats(self):
        with patch("tkinter.filedialog.askopenfilenames", return_value=()) as picker:
            self.assertFalse(main.select_document())
        filters = picker.call_args.kwargs["filetypes"]
        self.assertEqual(set(filters[0][1]), {"*.png", "*.jpg", "*.jpeg", "*.pdf"})

    def test_cancel_then_select(self):
        path = "My Documents/Photo ID.JPG"
        result = ExtractedData(name="Example")
        with (
            patch("builtins.input", side_effect=["1", "1", "2"]),
            patch("builtins.print"),
            patch.object(main, "select_document", side_effect=["", path]),
            patch.object(main, "process_document", return_value=result) as process,
            patch.object(main, "save_result") as save,
        ):
            main.main()
        process.assert_called_once_with(path)
        save.assert_called_once_with(result)

    def test_unsupported_file_is_rejected_even_if_selected(self):
        with (
            patch("builtins.input", side_effect=["1", "2"]),
            patch("builtins.print") as output,
            patch.object(main, "select_document", return_value=__file__),
            patch("ai_engine.get_client") as client,
            patch.object(main, "save_result") as save,
        ):
            main.main()
        client.assert_not_called()
        save.assert_not_called()
        self.assertTrue(any("Unsupported file format" in str(c) for c in output.call_args_list))
