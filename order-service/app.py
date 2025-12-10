import time
import logging
import random
import requests
from flask import Flask, request, jsonify, Response
from prometheus_client import Counter, Histogram, generate_latest, REGISTRY, CONTENT_TYPE_LATEST

app = Flask(__name__)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('order_service.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('order-service')

# Prometheus метрики
REQUEST_COUNT = Counter('order_service_requests_total', 'Total requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('order_service_request_duration_seconds', 'Request duration', ['endpoint'])
PAYMENT_CALLS = Counter('order_service_payment_calls_total', 'Payment service calls', ['status'])
ORDERS_CREATED = Counter('order_service_orders_created_total', 'Orders created')

# Статистика для кастомных метрик
request_times = []

@app.before_request
def start_timer():
    request.start_time = time.time()

@app.after_request
def record_metrics(response):
    duration = time.time() - request.start_time
    request_times.append(duration)
    # Храним только последние 1000 записей
    if len(request_times) > 1000:
        request_times.pop(0)
    
    REQUEST_COUNT.labels(
        method=request.method,
        endpoint=request.path,
        status=response.status_code
    ).inc()
    
    REQUEST_DURATION.labels(endpoint=request.path).observe(duration)
    
    # Логирование
    log_message = f"{request.method} {request.path} - {response.status_code} - {duration:.3f}s"
    if response.status_code >= 400:
        logger.error(log_message)
    else:
        logger.info(log_message)
    
    return response

@app.route('/health')
def health():
    return jsonify({
        "status": "healthy",
        "service": "order-service",
        "timestamp": time.time()
    })

@app.route('/metrics')
def metrics():
    return Response(generate_latest(REGISTRY), mimetype=CONTENT_TYPE_LATEST)

@app.route('/metrics/custom')
def custom_metrics():
    total_requests = len(request_times)
    error_requests = sum(1 for t in request_times if t > 1.0)  # упрощенная логика ошибок
    error_rate = (error_requests / total_requests * 100) if total_requests > 0 else 0
    avg_time = sum(request_times) / len(request_times) if request_times else 0
    
    return jsonify({
        "total_requests": total_requests,
        "error_requests": error_requests,
        "error_rate": round(error_rate, 2),
        "average_response_time": round(avg_time, 3)
    })

@app.route('/orders', methods=['POST'])
def create_order():
    """Создание заказа с вызовом платежного сервиса"""
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        amount = data.get('amount')
        
        if not user_id or not amount:
            return jsonify({"error": "Missing user_id or amount"}), 400
        
        # Имитация обработки заказа
        time.sleep(random.uniform(0.1, 0.3))
        
        # Вызов платежного сервиса
        payment_data = {
            "user_id": user_id,
            "amount": amount,
            "order_id": f"order_{int(time.time())}"
        }
        
        try:
            payment_response = requests.post(
                "http://payment-service:5001/payments",
                json=payment_data,
                timeout=5
            )
            
            if payment_response.status_code == 200:
                payment_result = payment_response.json()
                PAYMENT_CALLS.labels(status='success').inc()
                
                order = {
                    "order_id": payment_data["order_id"],
                    "user_id": user_id,
                    "amount": amount,
                    "status": "completed",
                    "payment_status": payment_result.get("status"),
                    "payment_id": payment_result.get("payment_id")
                }
                ORDERS_CREATED.inc()
                
                logger.info(f"Order created successfully: {order['order_id']}")
                return jsonify(order), 201
            else:
                PAYMENT_CALLS.labels(status='failed').inc()
                logger.error(f"Payment failed: {payment_response.status_code}")
                return jsonify({"error": "Payment processing failed"}), 402
                
        except requests.exceptions.RequestException as e:
            PAYMENT_CALLS.labels(status='error').inc()
            logger.error(f"Payment service error: {str(e)}")
            return jsonify({"error": "Payment service unavailable"}), 503
            
    except Exception as e:
        logger.error(f"Order creation error: {str(e)}")
        return jsonify({"error": "Internal server error"}), 500

@app.route('/orders/<order_id>')
def get_order(order_id):
    """Получение информации о заказе"""
    time.sleep(random.uniform(0.05, 0.15))
    return jsonify({
        "order_id": order_id,
        "status": "completed",
        "amount": 100.0,
        "user_id": 1
    })

if __name__ == '__main__':
    logger.info("Starting Order Service on port 5000")
    app.run(host='0.0.0.0', port=5000, debug=False)