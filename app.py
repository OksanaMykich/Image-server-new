"""
Сервер зображень — Python HTTP бекенд.
Обробляє завантаження зображень, валідацію та логування.
"""

import cgi
import html
import io
import json
import logging
import mimetypes
import os
import time
import uuid
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

import psycopg2
from PIL import Image

# Конфігурація
HOST = '0.0.0.0'
PORT = 8000
IMAGES_DIR = os.environ.get('IMAGES_DIR', '/app/images')
LOGS_DIR = os.environ.get('LOGS_DIR', '/app/logs')
STATIC_DIR = os.environ.get('STATIC_DIR', '/app/static')
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 МБ
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif'}

# Конфігурація БД
DB_HOST = os.environ.get('DB_HOST', 'localhost')
DB_PORT = os.environ.get('DB_PORT', '5432')
DB_NAME = os.environ.get('DB_NAME', 'images_db')
DB_USER = os.environ.get('DB_USER', 'postgres')
DB_PASSWORD = os.environ.get('DB_PASSWORD', 'postgres')

ITEMS_PER_PAGE = 10

# Налаштування логування
os.makedirs(LOGS_DIR, exist_ok=True)
os.makedirs(IMAGES_DIR, exist_ok=True)

logger = logging.getLogger('image_server')
logger.setLevel(logging.INFO)

file_handler = logging.FileHandler(os.path.join(LOGS_DIR, 'app.log'), encoding='utf-8')
file_handler.setLevel(logging.INFO)
formatter = logging.Formatter('[%(asctime)s] %(message)s', datefmt='%Y-%m-%d %H:%M:%S')
file_handler.setFormatter(formatter)
logger.addHandler(file_handler)

console_handler = logging.StreamHandler()
console_handler.setLevel(logging.INFO)
console_handler.setFormatter(formatter)
logger.addHandler(console_handler)

# Глобальне з'єднання з БД
_db_connection = None


def get_db_connection():
    """Отримати з'єднання з БД (з кешуванням та перепідключенням)."""
    global _db_connection
    if _db_connection is None or _db_connection.closed:
        _db_connection = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD
        )
        _db_connection.autocommit = False
    return _db_connection


def init_db():
    """Ініціалізація таблиці в БД з повторними спробами."""
    for attempt in range(1, 6):
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                CREATE TABLE IF NOT EXISTS images (
                    id SERIAL PRIMARY KEY,
                    filename VARCHAR(255) NOT NULL,
                    original_name VARCHAR(255) NOT NULL,
                    size INTEGER NOT NULL,
                    file_type VARCHAR(10) NOT NULL,
                    upload_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.commit()
            cur.close()
            logger.info('Таблицю images ініціалізовано.')
            return
        except Exception as e:
            logger.info('Спроба %d підключення до БД не вдалася: %s', attempt, str(e))
            if attempt < 5:
                time.sleep(2)
            else:
                raise


def close_db():
    """Закрити з'єднання з БД."""
    global _db_connection
    if _db_connection and not _db_connection.closed:
        _db_connection.close()
        logger.info("З'єднання з БД закрито.")


class ImageServerHandler(BaseHTTPRequestHandler):
    """HTTP обробник запитів для сервера зображень."""

    def do_GET(self):
        """Обробка GET запитів."""
        path = self.path.split('?')[0]

        if path == '/' or path == '':
            self._serve_file(os.path.join(STATIC_DIR, 'index.html'), 'text/html')
        elif path == '/upload':
            self._serve_file(os.path.join(STATIC_DIR, 'form', 'upload.html'), 'text/html')
        elif path.startswith('/image-uploader/'):
            file_path = os.path.join(STATIC_DIR, path.lstrip('/'))
            self._serve_static(file_path)
        elif path.startswith('/form/'):
            file_path = os.path.join(STATIC_DIR, path.lstrip('/'))
            self._serve_static(file_path)
        elif path.startswith('/images/'):
            file_path = os.path.join(IMAGES_DIR, os.path.basename(path))
            self._serve_static(file_path)
        elif path == '/images-list':
            self._serve_file(os.path.join(STATIC_DIR, 'form', 'images-list.html'), 'text/html')
        elif path == '/api/images':
            self._handle_images_api()
        else:
            self._send_error(404, 'Сторінку не знайдено')

    def _handle_images_api(self):
        """JSON API для списку зображень з пагінацією."""
        query_string = urlparse(self.path).query
        params = parse_qs(query_string)

        try:
            page = int(params.get('page', ['1'])[0])
            if page < 1:
                page = 1
        except ValueError:
            page = 1

        try:
            conn = get_db_connection()
            cur = conn.cursor()

            cur.execute("SELECT COUNT(*) FROM images")
            total = cur.fetchone()[0]

            total_pages = max(1, (total + ITEMS_PER_PAGE - 1) // ITEMS_PER_PAGE)

            if page > total_pages:
                page = total_pages

            offset = (page - 1) * ITEMS_PER_PAGE

            cur.execute("""
                SELECT id, filename, original_name, size, file_type, upload_time
                FROM images
                ORDER BY upload_time DESC
                LIMIT %s OFFSET %s
            """, (ITEMS_PER_PAGE, offset))

            rows = cur.fetchall()
            cur.close()

            items = []
            for row in rows:
                img_id, filename, original_name, size, file_type, upload_time = row
                items.append({
                    "id": img_id,
                    "filename": filename,
                    "original_name": original_name,
                    "size_kb": round(size / 1024, 1),
                    "file_type": file_type,
                    "upload_time": upload_time.strftime('%Y-%m-%d %H:%M:%S'),
                    "url": f"/images/{filename}"
                })

            self._send_json(200, {
                "items": items,
                "pagination": {
                    "page": page,
                    "total_pages": total_pages,
                    "total_items": total
                }
            })

        except Exception as e:
            logger.info('Помилка API списку: %s', str(e))
            self._send_json(500, {"error": "Помилка бази даних"})
    def do_POST(self):
        """Обробка POST запитів."""
        path = self.path.split('?')[0]

        if path == '/upload':
            self._handle_upload()
        elif path.startswith('/delete/'):
            self._handle_delete_by_id(path)
        else:
            self._send_error(404, 'Маршрут не знайдено')

    def do_DELETE(self):
        """Обробка DELETE запитів."""
        path = self.path.split('?')[0]

        if path.startswith('/images/delete/'):
            self._handle_delete_by_id(path)
        else:
            self._send_error(404, 'Маршрут не знайдено')

    def _handle_delete_by_id(self, path):
        id_str = path.split('/delete/')[-1]

        try:
            image_id = int(id_str)
        except ValueError:
            self._send_error(400, 'Невірний ID')
            return

        self._delete_image(image_id)

    def _delete_image(self, image_id):
        try:
            conn = get_db_connection()
            cur = conn.cursor()

            # 1. Отримуємо файл з БД
            cur.execute("SELECT filename FROM images WHERE id = %s", (image_id,))
            row = cur.fetchone()

            if not row:
                self._send_error(404, 'Зображення не знайдено')
                return

            filename = row[0]
            file_path = os.path.realpath(os.path.join(IMAGES_DIR, filename))

            if not file_path.startswith(os.path.realpath(IMAGES_DIR)):
                logger.error('Небезпечний шлях: %s', file_path)
                return

            # 2. Видаляємо файл з диску
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                    logger.info('Файл видалено з диску: %s', filename)
                except OSError as e:
                    logger.warning('Не вдалося видалити файл: %s (%s)', filename, str(e))
            else:
                logger.warning('Файл не знайдено: %s', file_path)

            # 3. Видаляємо запис з БД
            cur.execute("DELETE FROM images WHERE id = %s", (image_id,))
            conn.commit()

            logger.info('Видалено запис з БД: id=%s', image_id)

            # 4. Відповідь
            self._send_json(200, {'success': True})

        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                pass

            logger.error('Помилка видалення: %s', str(e))
            self._send_error(500, 'Помилка видалення')

        finally:
            try:
                cur.close()
            except Exception:
                pass


    def _handle_upload(self):
        """Обробка завантаження зображення."""
        content_type = self.headers.get('Content-Type', '')

        if 'multipart/form-data' not in content_type:
            logger.info('Помилка: невірний Content-Type (%s).', content_type)
            self._send_json(400, {
                'success': False,
                'error': 'Content-Type повинен бути multipart/form-data'
            })
            return

        content_length = int(self.headers.get('Content-Length', 0))
        if content_length > MAX_FILE_SIZE:
            logger.info('Помилка: файл занадто великий (%d байт).', content_length)
            self._send_json(400, {
                'success': False,
                'error': f'Файл занадто великий. Максимальний розмір: 5 МБ'
            })
            return

        try:
            form = cgi.FieldStorage(
                fp=self.rfile,
                headers=self.headers,
                environ={
                    'REQUEST_METHOD': 'POST',
                    'CONTENT_TYPE': content_type,
                }
            )
        except Exception as e:
            logger.info('Помилка: не вдалося розібрати форму (%s).', str(e))
            self._send_json(400, {
                'success': False,
                'error': 'Не вдалося розібрати дані форми'
            })
            return

        file_item = form['file'] if 'file' in form else None

        if file_item is None or not file_item.filename:
            logger.info('Помилка: файл не надано.')
            self._send_json(400, {
                'success': False,
                'error': 'Файл не надано'
            })
            return

        original_filename = os.path.basename(file_item.filename)
        _, ext = os.path.splitext(original_filename)
        ext = ext.lower()

        if ext not in ALLOWED_EXTENSIONS:
            logger.info('Помилка: непідтримуваний формат файлу (%s).', original_filename)
            self._send_json(400, {
                'success': False,
                'error': f'Непідтримуваний формат файлу. Дозволені: {", ".join(ALLOWED_EXTENSIONS)}'
            })
            return

        file_data = file_item.file.read()

        try:
            img = Image.open(io.BytesIO(file_data))
            img.verify()
        except Exception:
            logger.info('Помилка: файл не є дійсним зображенням (%s).', original_filename)
            self._send_json(400, {
                'success': False,
                'error': 'Файл не є дійсним зображенням'
            })
            return

        if len(file_data) > MAX_FILE_SIZE:
            logger.info('Помилка: файл занадто великий (%d байт).', len(file_data))
            self._send_json(400, {
                'success': False,
                'error': 'Файл занадто великий. Максимальний розмір: 5 МБ'
            })
            return

        unique_filename = uuid.uuid4().hex + ext
        save_path = os.path.join(IMAGES_DIR, unique_filename)

        try:
            with open(save_path, 'wb') as f:
                f.write(file_data)
        except OSError as e:
            logger.info('Помилка: не вдалося зберегти файл (%s).', str(e))
            self._send_json(500, {
                'success': False,
                'error': 'Не вдалося зберегти файл'
            })
            return

        # Зберігаємо метадані в БД
        file_type = ext.lstrip('.')
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO images (filename, original_name, size, file_type) VALUES (%s, %s, %s, %s)",
                (unique_filename, original_filename, len(file_data), file_type)
            )
            conn.commit()
            cur.close()
            logger.info('Метадані збережено в БД: %s', unique_filename)
        except Exception as e:
            logger.info('Помилка збереження в БД: %s', str(e))
            try:
                conn.rollback()
            except Exception:
                pass
            try:
                os.remove(save_path)
            except OSError:
                pass
            self._send_json(500, {
                'success': False,
                'error': 'Не вдалося зберегти метадані в базу даних'
            })
            return

        image_url = f'/images/{unique_filename}'
        logger.info('Успіх: зображення %s завантажено.', original_filename)

        self._send_json(200, {
            'success': True,
            'filename': unique_filename,
            'original_name': original_filename,
            'url': image_url
        })

    def _serve_file(self, file_path, content_type):
        """Віддати файл з вказаним Content-Type."""
        real_path = os.path.realpath(file_path)
        if not os.path.isfile(real_path):
            self._send_error(404, 'Файл не знайдено')
            return

        with open(real_path, 'rb') as f:
            data = f.read()

        self.send_response(200)
        self.send_header('Content-Type', f'{content_type}; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _serve_static(self, file_path):
        """Віддати статичний файл з автоматичним визначенням MIME-типу."""
        real_path = os.path.realpath(file_path)

        # Захист від path traversal
        allowed_dirs = [os.path.realpath(STATIC_DIR), os.path.realpath(IMAGES_DIR)]
        if not any(real_path.startswith(d) for d in allowed_dirs):
            self._send_error(403, 'Доступ заборонено')
            return

        if not os.path.isfile(real_path):
            self._send_error(404, 'Файл не знайдено')
            return

        mime_type, _ = mimetypes.guess_type(real_path)
        if mime_type is None:
            mime_type = 'application/octet-stream'

        with open(real_path, 'rb') as f:
            data = f.read()

        self.send_response(200)
        self.send_header('Content-Type', mime_type)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _send_json(self, status_code, data):
        """Відправити JSON відповідь."""
        response = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status_code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def _send_error(self, status_code, message):
        """Відправити помилку."""
        response = f'<html><body><h1>{status_code}</h1><p>{message}</p></body></html>'
        data = response.encode('utf-8')
        self.send_response(status_code)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, format, *args):
        """Перевизначення стандартного логування."""
        pass


def main():
    """Запуск сервера."""
    init_db()
    server = ThreadingHTTPServer((HOST, PORT), ImageServerHandler)
    logger.info('Сервер запущено на %s:%d', HOST, PORT)
    print(f'Сервер запущено на http://{HOST}:{PORT}')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info('Сервер зупинено.')
        print('\nСервер зупинено.')
        server.server_close()
        close_db()


if __name__ == '__main__':
    main()
