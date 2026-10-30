import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import soundfile as sf

from ai_voice.stt.engines.sherpa_onnx import transcribe_with_model
from ai_voice.stt.output import write_transcript_outputs


class SherpaAdapterTest(unittest.TestCase):
    def test_preserves_token_points_without_inventing_sentence_alignment(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "stereo.wav"
            sf.write(source, np.full((16000, 2), 0.25), 16000)
            stream = Mock()
            stream.result = SimpleNamespace(
                text="你好", lang="<|zh|>", tokens=["你", "好"],
                timestamps=[0.2, 0.5], durations=[],
            )
            model = Mock()
            model.create_stream.return_value = stream
            result = transcribe_with_model(source, model)
            waveform = stream.accept_waveform.call_args.args[1]
            self.assertEqual(waveform.shape, (16000,))
            self.assertAlmostEqual(float(waveform[0]), 0.25)
            self.assertEqual(result.language, "zh")
            self.assertEqual(result.metadata["raw_result"]["timestamps"], [0.2, 0.5])
            self.assertEqual((result.segments[0].start, result.segments[0].end), (0, 1))
            write_transcript_outputs(result, Path(folder) / "out")
            self.assertIn("00:00:01,000", (Path(folder) / "out/stereo.srt").read_text())

    def test_rejects_unsupported_rate_and_long_audio_before_decode(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "input.wav"
            for rate, frames in [(8000, 8000), (16000, 16000 * 31), (16000, 0)]:
                with self.subTest(rate=rate, frames=frames):
                    sf.write(source, np.zeros(frames), rate)
                    model = Mock()
                    with self.assertRaises(ValueError):
                        transcribe_with_model(source, model)
                    model.create_stream.assert_not_called()


if __name__ == "__main__":
    unittest.main()
