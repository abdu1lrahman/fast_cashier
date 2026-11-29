from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser
from ultralytics import YOLO
from PIL import Image
import io
from django.shortcuts import render


model = YOLO('yolo26s.pt')  

def index(request):
    return render(request, 'receipt.html')

class ObjectDetectionView(APIView):
    # This parser allows Django to accept file uploads
    parser_classes = [MultiPartParser]

    def post(self, request):
        # 1. Check if an image was sent
        if 'image' not in request.FILES:
            return Response({"error": "No image provided"}, status=400)

        # 2. Read the image into memory
        image_file = request.FILES['image']
        image_bytes = image_file.read()
        img = Image.open(io.BytesIO(image_bytes))

        # 3. Run the YOLO model on the image
        results = model(img, device=0)

        # 4. Extract the data into a clean dictionary
        detections = []
        for result in results:
            for box in result.boxes:
                x1, y1, x2, y2 = box.xyxy[0].tolist() # Bounding box coordinates
                confidence = box.conf[0].item()       # Confidence score
                class_id = int(box.cls[0].item())     # Class ID number
                class_name = model.names[class_id]    # Class name (e.g., 'car', 'person')

                detections.append({
                    "object": class_name,
                    "confidence": round(confidence, 2),
                    "bounding_box": {"x1": x1, "y1": y1, "x2": x2, "y2": y2}
                })

        # 5. Return the JSON response
        return Response({"detections": detections})