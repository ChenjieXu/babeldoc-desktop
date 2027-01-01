"""Check the cv2 provider and RapidOCR image conversion before freezing the app."""

from importlib.metadata import packages_distributions


def main():
    providers = packages_distributions().get("cv2", [])
    if providers != ["opencv-python-headless"]:
        raise SystemExit(
            f"Expected only opencv-python-headless for cv2, found {providers}"
        )

    import numpy as np
    from cv2.version import headless
    from rapidocr_onnxruntime.utils import LoadImage

    if not headless:
        raise SystemExit("The installed cv2 files do not match the headless provider")

    gray = np.array([[0, 127, 255]], dtype=np.uint8)
    image = LoadImage()(gray)
    np.testing.assert_array_equal(image, np.repeat(gray[:, :, None], 3, axis=2))
    print("Verified opencv-python-headless and RapidOCR grayscale conversion")


if __name__ == "__main__":
    main()
