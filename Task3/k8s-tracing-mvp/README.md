# Jaeger в Minikube с сервисами

## Описание
Развертывание Jaeger в Minikube с двумя сервисами, которые:
1. Взаимодействуют между собой
2. Отправляют трейсы в Jaeger

## Требования
- Minikube
- kubectl
- Docker

## Установка

### 1. Запуск Minikube 
```bash
minikube start --addons=ingress 
```
Ingress нужен для вызовов

### 2. Установка cert-manager
```bash
kubectl apply -f https://github.com/cert-manager/cert-manager/releases/download/v1.13.3/cert-manager.yaml
```

### 3. Развертывание Jaeger
```bash
kubectl create namespace observability
kubectl create -f https://github.com/jaegertracing/jaeger-operator/releases/download/v1.51.0/jaeger-operator.yaml -n observability
kubectl apply -f k8s/jaeger-instance.yaml
```

### 4. Сборка и деплой сервисов
```bash
# Сборка образов
minikube image build -t service-a:latest services/service-a/
minikube image build -t service-b:latest services/service-b/

# Развертывание
kubectl apply -f k8s/services.yaml
```

## Проверка работы

### Доступ к Jaeger UI
```bash
kubectl port-forward svc/simplest-query 16686:16686
```
Откройте в браузере: http://localhost:16686

### Тестирование сервисов
```bash
# Вызов service-a, который вызывает service-b
kubectl exec -it $(kubectl get pods -l app=service-a -o jsonpath='{.items[0].metadata.name}') -- wget -qO- http://service-a:8080
```

## Структура проекта
- `services/service-a/` - Исходный код service-a
- `services/service-b/` - Исходный код service-b  
- `k8s/services.yaml` - Конфигурация Kubernetes для сервисов
- `jaeger-instance.yaml` - Конфигурация Jaeger

## Решение (задание 3.1)

### Сервисы

| Сервис | Роль | Метод | Что делает |
| --- | --- | --- | --- |
| `service-a` | сервис заказов | `GET /` | создаёт номер заказа, вызывает `service-b`, возвращает заказ со стоимостью |
| `service-b` | сервис расчёта стоимости | `GET /price?order_id=…` | имитирует расчёт по 3D-модели, возвращает стоимость |

Язык — Python 3.12 (Flask). Трейсинг — OpenTelemetry SDK:

- `opentelemetry-instrumentation-flask` создаёт спан на каждый входящий запрос;
- `opentelemetry-instrumentation-requests` создаёт спан исходящего вызова и передаёт контекст в `service-b` заголовком
  `traceparent` (W3C Trace Context), поэтому вызов целиком попадает в один трейс;
- ручные спаны `order.create` и `price.calculate` с атрибутами `order.id`, `price.model.polygons`,
  `price.model.complexity`;
- экспорт — OTLP/HTTP в коллектор Jaeger `simplest-collector:4318` (переменная `OTEL_EXPORTER_OTLP_ENDPOINT`).

### Что изменено в исходных конфигурациях

- `k8s/services.yaml`: в оба деплоймента добавлена переменная `OTEL_EXPORTER_OTLP_ENDPOINT`, в `service-a` — ещё и
  `SERVICE_B_URL`.
- Образы собираются на `python:3.12-alpine`: в нём есть `wget`, который нужен для проверочного вызова через
  `kubectl exec`.

### Известная проблема jaeger-operator 1.51.0

Манифест оператора ссылается на образ `gcr.io/kubebuilder/kube-rbac-proxy:v0.13.1`, который удалён из gcr.io. Под
оператора зависает в `ImagePullBackOff`. После шага 3 замените образ на тот же из quay.io:

```bash
kubectl -n observability set image deployment/jaeger-operator kube-rbac-proxy=quay.io/brancz/kube-rbac-proxy:v0.13.1
kubectl -n observability rollout status deployment/jaeger-operator
```

Затем примените `k8s/jaeger-instance.yaml`.

### Результат

Вызов `service-a` → `service-b` виден в Jaeger одним трейсом:

```
service-a  GET /
└─ service-a  order.create        (order.id)
   └─ service-a  GET               (исходящий вызов)
      └─ service-b  GET /price
         └─ service-b  price.calculate   (order.id, price.model.polygons, price.model.complexity)
```

Скриншот — [../jaeger-trace-screenshot.png](../jaeger-trace-screenshot.png).
