import time
import logging
import random
from flask import Flask, request, jsonify, Response
from prometheus_client import Counter, Histogram, generate_latest, REGISTRY, CONTENT_TYPE_LATEST

app = Flask(__name__)

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('payment_service.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('payment-service')

# Prometheus метрики
REQUEST_COUNT = Counter('payment_service_requests_total', 'Total requests', ['method', 'endpoint', 'status'])
REQUEST_DURATION = Histogram('payment_service_request_duration_seconds', 'Request duration', ['endpoint'])
PAYMENTS_PROCESSED = Counter('payment_service_payments_processed_total', 'Payments processed', ['status'])

# Статистика для кастомных метрик
request_times = []

@app.before_request
def start_timer():
    request.start_time = time.time()

@app.after_request
def record_metrics(response):
    duration = time.time() - request.start_time
    request_times.append(duration)
    if len(request_times) > 1000:
        request_times.pop(0)
    
    REQUEST_COUNT.labels(
        method=request.method,
        endpoint=request.path,
        status=response.status_code
    ).inc()
    
    REQUEST_DURATION.labels(endpoint=request.path).observe(duration)
    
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
        "service": "payment-service",
        "timestamp": time.time()
    })

@app.route('/metrics')
def metrics():
    return Response(generate_latest(REGISTRY), mimetype=CONTENT_TYPE_LATEST)

@app.route('/metrics/custom')
def custom_metrics():
    total_requests = len(request_times)
    error_requests = sum(1 for t in request_times if t > 0.5)  # упрощенная логика
    error_rate = (error_requests / total_requests * 100) if total_requests > 0 else 0
    avg_time = sum(request_times) / len(request_times) if request_times else 0
    
    return jsonify({
        "total_requests": total_requests,
        "error_requests": error_requests,
        "error_rate": round(error_rate, 2),
        "average_response_time": round(avg_time, 3)
    })

@app.route('/payments', methods=['POST'])
def process_payment():
    """Обработка платежа"""
    try:
        data = request.get_json()
        user_id = data.get('user_id')
        amount = data.get('amount')
        order_id = data.get('order_id')
        
        if not all([user_id, amount, order_id]):
            return jsonify({"error": "Missing required fields"}), 400
        
        # Имитация обработки платежа
        processing_time = random.uniform(0.1, 0.8)
        time.sleep(processing_time)
        
        # 15% вероятность ошибки платежа для тестирования
        if random.random() < 0.15:
            PAYMENTS_PROCESSED.labels(status='failed').inc()
            logger.error(f"Payment failed for order {order_id}")
            return jsonify({
                "error": "Payment declined",
                "reason": "Insufficient funds"
            }), 402
        
        # Успешный платеж
        payment_id = f"pay_{int(time.time())}_{random.randint(1000, 9999)}"
        PAYMENTS_PROCESSED.labels(status='success').inc()
        
        logger.info(f"Payment processed successfully: {payment_id} for order {order_id}")
        
        return jsonify({
            "payment_id": payment_id,
            "status": "completed",
            "amount": amount,
            "order_id": order_id
        })
        
    except Exception as e:
        logger.error(f"Payment processing error: {str(e)}")
        PAYMENTS_PROCESSED.labels(status='error').inc()
        return jsonify({"error": "Internal server error"}), 500

if __name__ == '__main__':
    logger.info("Starting Payment Service on port 5001")
    app.run(host='0.0.0.0', port=5001, debug=False)