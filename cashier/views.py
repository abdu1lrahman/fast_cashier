from io import BytesIO

from django.core.cache import cache
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST
from PIL import Image

from .detector import detect_products
from .models import Bill, BillItem, Product


def save_last_scan(ok, message):
    """Remembers the latest scan result so the web page can show it."""
    cache.set("last_scan", {"ok": ok, "message": message,
                            "time": timezone.now().isoformat()}, None)


@transaction.atomic
def add_to_bill(found):
    """found is a list of (Product, quantity). Uses the open bill, or creates one."""
    bill = Bill.objects.select_for_update().filter(status="OPEN").order_by("-id").first()
    if bill is None:
        bill = Bill.objects.create()

    for product, qty in found:
        item, created = BillItem.objects.get_or_create(
            bill=bill,
            product=product,
            defaults={"quantity": qty, "unit_price": product.price},
        )
        if not created:  # already on the bill: just increase the quantity
            BillItem.objects.filter(pk=item.pk).update(quantity=F("quantity") + qty)
    return bill


@csrf_exempt  # the ESP32 can't send a CSRF token
@require_POST
def scan(request):
    # Accepts a raw JPEG body (easiest on ESP32) or a multipart field named "image"
    if request.content_type == "multipart/form-data":
        upload = request.FILES.get("image")
        data = upload.read() if upload else b""
    else:
        data = request.body

    try:
        image = Image.open(BytesIO(data)).convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError):
        save_last_scan(False, "Received an invalid image")
        return JsonResponse({"error": "invalid image"}, status=400)

    detections = detect_products(image)

    found, unknown = [], []
    for label, qty in detections.items():
        # Only labels that exist in the Product table get billed
        product = Product.objects.filter(name__iexact=label).first()
        if product:
            found.append((product, qty))
        else:
            unknown.append(label)

    if not found:
        message = (f"Not in Product table: {', '.join(unknown)}"
                   if unknown else "Nothing detected")
        save_last_scan(False, message)
        return JsonResponse({"error": message}, status=404)

    bill = add_to_bill(found)
    added = ", ".join(f"{qty}x {p.name}" for p, qty in found)
    save_last_scan(True, f"Added {added}")

    return JsonResponse({"bill_id": bill.id, "added": added,
                         "ignored": unknown, "total": str(bill.total_price())})


@never_cache
@require_GET
def current_bill(request):
    """Polled by the web page."""
    bill = (Bill.objects.filter(status="OPEN")
            .prefetch_related("items__product").order_by("-id").first())
    data = None
    if bill:
        data = {
            "id": bill.id,
            "total": f"{bill.total_price():.2f}",
            "items": [
                {"name": i.product.name, "quantity": i.quantity,
                 "unit_price": f"{i.unit_price:.2f}",
                 "subtotal": f"{i.subtotal():.2f}"}
                for i in bill.items.all()
            ],
        }
    return JsonResponse({"bill": data, "last_scan": cache.get("last_scan")})


@require_POST
def close_bill(request, bill_id):
    Bill.objects.filter(pk=bill_id, status="OPEN").update(status="CLOSED")
    return JsonResponse({"ok": True})


@require_GET
def bill_page(request):
    return render(request, "bill.html")