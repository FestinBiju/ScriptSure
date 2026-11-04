import base64
from io import BytesIO

from PIL import Image, ImageDraw

from app.config import Settings
from app.pipeline import Pipeline
from app.schemas import Line, Word


def test_date_and_measurement_pixels_survive_on_patient_name_line(detector):
    value = "Patient: Alex DOB: 14/03/1987 Weight: 70 kg"
    words = []
    cursor = 0
    for token, x0, x1 in [
        ("Patient:", 5, 75),
        ("Alex", 90, 140),
        ("DOB:", 160, 200),
        ("14/03/1987", 220, 340),
        ("Weight:", 370, 440),
        ("70", 460, 485),
        ("kg", 495, 520),
    ]:
        start = value.index(token, cursor)
        words.append(
            Word(token, start, start + len(token), [[x0, 10], [x1, 10], [x1, 35], [x0, 35]])
        )
        cursor = start + len(token)
    line = Line(value, 0.99, [[5, 10], [520, 10], [520, 35], [5, 35]], words)

    class OCR:
        name = "test"

        def extract(self, image):
            return [line]

    source = Image.new("RGB", (550, 60), "white")
    draw = ImageDraw.Draw(source)
    draw.rectangle((90, 12, 140, 33), fill="blue")
    draw.rectangle((220, 12, 340, 33), fill="green")
    draw.rectangle((460, 12, 520, 33), fill="red")
    data = BytesIO()
    source.save(data, "PNG")
    result = Pipeline(OCR(), detector, Settings()).process(data.getvalue(), "test.png")
    output = Image.open(BytesIO(base64.b64decode(result.masked_image_base64)))
    assert output.getpixel((110, 20)) == (0, 0, 0)
    for box in [(220, 10, 341, 36), (460, 10, 521, 36)]:
        assert output.crop(box).tobytes() == source.crop(box).tobytes()
    assert "14/03/1987" in result.masked_text and "Weight: 70 kg" in result.masked_text
    assert all(e.kind != "DATE" for e in result.entities)
