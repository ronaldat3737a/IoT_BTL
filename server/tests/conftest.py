"""Cấu hình giả cho bộ test. Biến môi trường được ưu tiên hơn server/.env."""
import os

# Cổng 1 không có dịch vụ nào, test không chạm vào database thật
os.environ["DATABASE_URL"] = "postgresql+psycopg://test_user:test_password@127.0.0.1:1/test_db"
os.environ["JWT_SECRET_KEY"] = "test-only-secret-key-with-at-least-32-characters"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"
