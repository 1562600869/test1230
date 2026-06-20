import json
import os
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import db

PORT = 6847
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

class RequestHandler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(body)

    def send_html(self, html, status=200):
        body = html.encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/' or path == '/index.html':
            with open(os.path.join(BASE_DIR, 'index.html'), 'r', encoding='utf-8') as f:
                html = f.read()
            self.send_html(html)
            return

        if path == '/api/animals':
            query = parse_qs(parsed.query)
            status = query.get('status', [None])[0]
            animals = db.get_animals(status)
            self.send_json({'success': True, 'data': animals})
            return

        if path == '/api/animals/active':
            animals = db.get_active_animals()
            self.send_json({'success': True, 'data': animals})
            return

        if path.startswith('/api/animals/'):
            animal_id = path[len('/api/animals/'):]
            animal = db.get_animal_by_id(animal_id)
            if animal:
                self.send_json({'success': True, 'data': animal})
            else:
                self.send_json({'success': False, 'message': '动物不存在'}, 404)
            return

        if path == '/api/treatments':
            query = parse_qs(parsed.query)
            animal_id = query.get('animal_id', [None])[0]
            records = db.get_treatment_records(animal_id)
            self.send_json({'success': True, 'data': records})
            return

        if path == '/api/stats/monthly-category':
            stats = db.get_monthly_category_stats()
            self.send_json({'success': True, 'data': stats})
            return

        self.send_json({'success': False, 'message': 'Not Found'}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8')
        data = {}
        if body:
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                self.send_json({'success': False, 'message': '无效的JSON'}, 400)
                return

        if path == '/api/animals':
            try:
                animal_id = data['id']
                species = data['species']
                category = data['category']
                injury_cause = data['injury_cause']
                arrival_date = data['arrival_date']
                success, msg = db.add_animal(animal_id, species, category, injury_cause, arrival_date)
                if success:
                    self.send_json({'success': True, 'message': msg})
                else:
                    self.send_json({'success': False, 'message': msg}, 400)
            except KeyError as e:
                self.send_json({'success': False, 'message': f'缺少字段: {e}'}, 400)
            return

        if path == '/api/treatments':
            try:
                animal_id = data['animal_id']
                treatment_date = data['treatment_date']
                measures = data['measures']
                veterinarian = data['veterinarian']
                cost = int(data.get('cost', 0))
                success, msg = db.add_treatment_record(animal_id, treatment_date, measures, veterinarian, cost)
                if success:
                    self.send_json({'success': True, 'message': msg})
                else:
                    self.send_json({'success': False, 'message': msg}, 400)
            except KeyError as e:
                self.send_json({'success': False, 'message': f'缺少字段: {e}'}, 400)
            return

        if path == '/api/release':
            try:
                animal_id = data['animal_id']
                release_date = data['release_date']
                success, msg = db.register_release(animal_id, release_date)
                if success:
                    self.send_json({'success': True, 'message': msg})
                else:
                    self.send_json({'success': False, 'message': msg}, 400)
            except KeyError as e:
                self.send_json({'success': False, 'message': f'缺少字段: {e}'}, 400)
            return

        if path == '/api/death':
            try:
                animal_id = data['animal_id']
                death_date = data['death_date']
                death_cause = data['death_cause']
                success, msg = db.register_death(animal_id, death_date, death_cause)
                if success:
                    self.send_json({'success': True, 'message': msg})
                else:
                    self.send_json({'success': False, 'message': msg}, 400)
            except KeyError as e:
                self.send_json({'success': False, 'message': f'缺少字段: {e}'}, 400)
            return

        if path == '/api/animals/status':
            try:
                animal_id = data['animal_id']
                status = data['status']
                if status not in ('救治中', '待放归', '已放归', '已死亡'):
                    self.send_json({'success': False, 'message': '无效状态'}, 400)
                    return
                success = db.update_animal_status(animal_id, status)
                if success:
                    self.send_json({'success': True, 'message': '状态更新成功'})
                else:
                    self.send_json({'success': False, 'message': '动物不存在'}, 404)
            except KeyError as e:
                self.send_json({'success': False, 'message': f'缺少字段: {e}'}, 400)
            return

        self.send_json({'success': False, 'message': 'Not Found'}, 404)

    def log_message(self, format, *args):
        print(f"[{self.log_date_time_string()}] {format % args}")

def main():
    db.init_db()
    server = HTTPServer(('0.0.0.0', PORT), RequestHandler)
    print(f'野生动物救助站管理系统已启动: http://localhost:{PORT}')
    print(f'按 Ctrl+C 停止服务')
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\n服务已停止')
        server.server_close()

if __name__ == '__main__':
    main()
