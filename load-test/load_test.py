import requests
import time
import random
import threading
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_order():
    """Создание тестового заказа"""
    while True:
        try:
            order_data = {
                "user_id": random.randint(1, 100),
                "amount": random.randint(100, 1000)
            }
            response = requests.post(
                "http://order-service:5000/orders",
                json=order_data,
                timeout=10
            )
            logger.info(f"Order creation: {response.status_code}")
        except Exception as e:
            logger.error(f"Order creation failed: {e}")
        
        time.sleep(random.uniform(0.5, 2))

def health_checks():
    """Периодические проверки здоровья"""
    while True:
        try:
            order_health = requests.get("http://order-service:5000/health", timeout=5)
            payment_health = requests.get("http://payment-service:5001/health", timeout=5)
            logger.info(f"Health - Order: {order_health.status_code}, Payment: {payment_health.status_code}")
        except Exception as e:
            logger.error(f"Health check failed: {e}")
        
        time.sleep(30)

if __name__ == "__main__":
    # Запускаем 3 потока для создания заказов
    for _ in range(3):
        threading.Thread(target=create_order, daemon=True).start()
    
    # Запускаем health checks
    threading.Thread(target=health_checks, daemon=True).start()
    
    # Бесконечный цикл
    while True:
        time.sleep(1)