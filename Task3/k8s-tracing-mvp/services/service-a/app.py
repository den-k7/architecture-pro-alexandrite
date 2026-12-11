"""service-a — сервис заказов: GET / запрашивает стоимость заказа у service-b (сервиса расчёта)."""
import os
import uuid

import requests
from flask import Flask, jsonify
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

# Трейсы уходят в Jaeger по OTLP/HTTP; адрес коллектора задаётся переменной OTEL_EXPORTER_OTLP_ENDPOINT
provider = TracerProvider(resource=Resource.create({"service.name": "service-a"}))
provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
trace.set_tracer_provider(provider)
tracer = trace.get_tracer("service-a")

app = Flask(__name__)
# Входящие HTTP-запросы и исходящие вызовы requests создают спаны,
# а контекст трейса уходит в service-b заголовком traceparent
FlaskInstrumentor().instrument_app(app)
RequestsInstrumentor().instrument()

SERVICE_B_URL = os.getenv("SERVICE_B_URL", "http://service-b:8080/price")


@app.get("/")
def create_order():
    order_id = str(uuid.uuid4())
    with tracer.start_as_current_span("order.create") as span:
        span.set_attribute("order.id", order_id)
        span.set_attribute("order.channel", "b2c")
        price = requests.get(SERVICE_B_URL, params={"order_id": order_id}, timeout=5).json()
        span.set_attribute("order.status.to", "PRICE_CALCULATED")
    return jsonify({"order_id": order_id, "status": "PRICE_CALCULATED", "price": price})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
