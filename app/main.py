import sys
import os
import threading
import socket
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, render_template, request, jsonify
import webview
from search import SearchEngine


def _resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), relative_path)


def _find_free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


flask_app = Flask(
    __name__,
    template_folder=_resource_path('templates'),
    static_folder=_resource_path('static'),
)

engine = SearchEngine()


class Api:
    """Exposed to JavaScript via pywebview.api.*"""

    def open_url(self, url):
        import webbrowser
        webbrowser.open(url)


@flask_app.route('/')
def index():
    return render_template('index.html')


@flask_app.route('/search', methods=['POST'])
def search():
    data = request.get_json()
    query = data.get('query', '').strip()
    algorithm = data.get('algorithm', 'vsm')
    k = int(data.get('k', 5))

    if not query:
        return jsonify({'results': [], 'error': 'Query kosong'})

    try:
        if algorithm == 'vsm':
            results = engine.search_vsm(query)
        elif algorithm == 'knn':
            results = engine.search_knn(query, k=k)
        elif algorithm == 'extended_boolean':
            results = engine.search_extended_boolean(query)
        else:
            return jsonify({'results': [], 'error': 'Algoritma tidak dikenal'})

        return jsonify({'results': results, 'total': len(results)})
    except Exception as e:
        return jsonify({'results': [], 'error': str(e)})


def _start_flask(port):
    flask_app.run(host='127.0.0.1', port=port, debug=False, use_reloader=False)


if __name__ == '__main__':
    port = _find_free_port()
    t = threading.Thread(target=_start_flask, args=(port,), daemon=True)
    t.start()
    time.sleep(1.5)

    api = Api()
    window = webview.create_window(
        'Mesin Pencari Artikel IJID',
        f'http://127.0.0.1:{port}',
        js_api=api,
        width=1100,
        height=750,
        resizable=True,
        min_size=(800, 600),
    )
    webview.start()
