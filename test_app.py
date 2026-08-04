import unittest
import tempfile
import shutil
from pathlib import Path
from app import app


class TestApp(unittest.TestCase):
    def setUp(self):
        self.test_dir = Path(tempfile.mkdtemp())
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        self.client = app.test_client()

    def tearDown(self):
        shutil.rmtree(self.test_dir, ignore_errors=True)

    def test_index_get(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Auto File Organizer Pro', response.data)

    def test_preview_post_modes(self):
        (self.test_dir / "sample.txt").write_text("hello")
        response = self.client.post('/preview', data={
            'folder_path': str(self.test_dir),
            'recursive': '',
            'mode': 'size'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'sample.txt', response.data)

    def test_undo_history_api(self):
        response = self.client.get('/api/undo-history')
        self.assertEqual(response.status_code, 200)
        json_data = response.get_json()
        self.assertTrue(json_data['success'])

    def test_watcher_api(self):
        # Status
        res_status = self.client.get('/api/watcher/status')
        self.assertEqual(res_status.status_code, 200)

        # Start watcher
        res_start = self.client.post('/api/watcher/start', json={
            'folder_path': str(self.test_dir),
            'mode': 'category',
            'recursive': False
        })
        self.assertEqual(res_start.status_code, 200)
        self.assertTrue(res_start.get_json()['success'])

        # Stop watcher
        res_stop = self.client.post('/api/watcher/stop')
        self.assertEqual(res_stop.status_code, 200)
        self.assertTrue(res_stop.get_json()['success'])


if __name__ == '__main__':
    unittest.main()
