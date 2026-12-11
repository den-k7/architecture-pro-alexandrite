"""service-b — сервис расчёта стоимости: GET /price считает стоимость заказа (имитация расчёта по 3D-модели)."""
import random
import time

from flask import Flask, jsonify, request
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

provider = TracerProvider(resource=Resource.create({"service.name": "service-b"}))
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("service-b")

app = Flask(__name__)
# Входящий заголовок traceparent продолжает трейс, начатый в service-a
FlaskInstrumentor().instrument_app(app)


@app.get("/price")
def price():
    order_id = request.args.get("order_id", "")
    with tracer.start_as_current_span("price.calculate") as span:
        polygons = random.randint(10_000, 500_000)
        span.set_attribute("order.id", order_id)
        span.set_attribute("price.model.polygons", polygons)
        span.set_attribute("price.model.complexity", "simple" if polygons < 100_000 else "complex")
        time.sleep(polygons / 1_000_000)  # имитация расчёта: чем больше полигонов, тем дольше
        amount = round(polygons * 0.05, 2)
        span.set_attribute("price.result", "ok")
    return jsonify({"order_id": order_id, "amount": amount, "currency": "RUB"})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
