import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import soundfile as sf

from ai_voice.stt.engines.funasr_models import transcribe_with_model


class FunasrModelsTest(unittest.TestCase):
    def test_display_cleanup_preserves_alignment_source(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "sample.wav"
            sf.write(source, np.zeros(16000), 16000)
            raw = {"text": "你 好 hello world", "timestamp": [[100, 200], [200, 300]]}
            model = Mock()
            model.generate.return_value = [raw]
            model.model.parameters.return_value = iter([SimpleNamespace(dtype="float32")])
            result = transcribe_with_model(source, model, "paraformer-zh")
            self.assertEqual(result.text, "你好 hello world")
            self.assertEqual(result.metadata["raw_result"], raw)
            self.assertTrue(model.generate.call_args.kwargs["output_timestamp"])
            self.assertEqual(result.segments[0].end, 1)

    def test_empty_results_and_invalid_audio(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "sample.wav"
            sf.write(source, np.zeros(16000), 16000)
            model = Mock()
            model.generate.return_value = []
            model.model.parameters.return_value = iter([SimpleNamespace(dtype="float32")])
            result = transcribe_with_model(source, model, "paraformer-zh")
            self.assertEqual(result.segments, [])
            sf.write(source, np.zeros(8000), 8000)
            with self.assertRaises(ValueError):
                transcribe_with_model(source, model, "paraformer-zh")


if __name__ == "__main__":
    unittest.main()
