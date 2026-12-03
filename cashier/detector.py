from collections import Counter
from ultralytics import YOLO

# Loaded once at startup, not on every request
model = YOLO("yolo26s.pt")


# This function Takes an image, returns e.g. {"donut": 2}
def detect_products(image, conf=0.5):
    # verbose=False disables detailed prediction output in the console
    result = model.predict(image, conf=conf, verbose=False, device=0)[0]
    # for example input is ["donut", "donut", "coffee"]
    # the output will be Counter["donut": 2, "coffee": 1]
    return Counter(result.names[int(c)] for c in result.boxes.cls.tolist())
