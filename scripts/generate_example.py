"""Generate a fictional mixed-font fixture; the script font is not real handwriting."""

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]


def font(size, handwritten=False):
    candidates = [
        Path("C:/Windows/Fonts/segoepr.ttf") if handwritten else Path("C:/Windows/Fonts/arial.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
    ]
    for candidate in candidates:
        if candidate.exists():
            return ImageFont.truetype(str(candidate), size)
    return ImageFont.load_default(size=size)


def generate():
    image = Image.new("RGB", (1400, 1550), "white")
    draw = ImageDraw.Draw(image)
    draw.text((85, 70), "CLINICAL VISIT NOTE", font=font(48), fill="#243838")
    draw.text((85, 145), "FICTIONAL SAMPLE - FOR TESTING ONLY", font=font(22), fill="#627474")
    draw.line((85, 200, 1315, 200), fill="#b6c5c5", width=2)
    fields = [
        "Patient name: Alex Morgan",
        "DOB: 14/03/1987",
        "Address: 18 Cedar Lane, Springfield, Illinois 62704",
        "Phone: +1 (202) 555-0187",
        "Relative: Jamie Morgan",
        "Employer: Northstar Studio",
        "Appointment: 23 October 2026",
    ]
    for index, text in enumerate(fields):
        draw.text((85, 255 + index * 82), text, font=font(34), fill="#202828")
    draw.line((85, 855, 1315, 855), fill="#b6c5c5", width=2)
    draw.text((85, 905), "Clinical notes", font=font(32), fill="#243838")
    for index, text in enumerate(
        [
            "Mild cough for three days.",
            "Rest and maintain hydration.",
            "No known drug allergies.",
        ]
    ):
        draw.text((90, 980 + index * 85), text, font=font(36, handwritten=True), fill="#24496c")
    draw.text(
        (85, 1430),
        "Example document. All patient details are fictional.",
        font=font(23),
        fill="#627474",
    )
    destination = ROOT / "frontend" / "assets" / "example.png"
    destination.parent.mkdir(parents=True, exist_ok=True)
    image.save(destination)
    print(destination)


if __name__ == "__main__":
    generate()
