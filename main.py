import sqlite3
import string
import random
import re
from flask import Flask, request, jsonify, render_template_string, redirect, url_for
from urllib.parse import urlparse
import os

app = Flask(__name__)

# Database setup
DATABASE = 'urls.db'

def init_db():
    """Initialize the database with the urls table."""
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS urls (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            short_code TEXT UNIQUE NOT NULL,
            original_url TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            click_count INTEGER DEFAULT 0
        )
    ''')
    conn.commit()
    conn.close()

def generate_short_code(length=6):
    """Generate a random short code."""
    chars = string.ascii_letters + string.digits
    return ''.join(random.choice(chars) for _ in range(length))

def is_valid_url(url):
    """Validate if the given string is a valid URL."""
    try:
        result = urlparse(url)
        return all([result.scheme, result.netloc])
    except:
        return False

def get_db_connection():
    """Get database connection."""
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def store_url(original_url, custom_code=None):
    """Store URL mapping in database."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Generate short code if not provided
    if not custom_code:
        while True:
            short_code = generate_short_code()
            cursor.execute('SELECT id FROM urls WHERE short_code = ?', (short_code,))
            if not cursor.fetchone():
                break
    else:
        short_code = custom_code
        # Check if custom code already exists
        cursor.execute('SELECT id FROM urls WHERE short_code = ?', (short_code,))
        if cursor.fetchone():
            conn.close()
            return None, "Custom code already exists"
    
    try:
        cursor.execute(
            'INSERT INTO urls (short_code, original_url) VALUES (?, ?)',
            (short_code, original_url)
        )
        conn.commit()
        conn.close()
        return short_code, None
    except sqlite3.IntegrityError:
        conn.close()
        return None, "Short code already exists"

def get_original_url(short_code):
    """Retrieve original URL and increment click count."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute('SELECT original_url FROM urls WHERE short_code = ?', (short_code,))
    result = cursor.fetchone()
    
    if result:
        # Increment click count
        cursor.execute(
            'UPDATE urls SET click_count = click_count + 1 WHERE short_code = ?',
            (short_code,)
        )
        conn.commit()
        original_url = result['original_url']
    else:
        original_url = None
    
    conn.close()
    return original_url

def get_url_stats(short_code):
    """Get URL statistics."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    cursor.execute(
        'SELECT original_url, click_count, created_at FROM urls WHERE short_code = ?',
        (short_code,)
    )
    result = cursor.fetchone()
    conn.close()
    
    if result:
        return {
            'short_code': short_code,
            'original_url': result['original_url'],
            'click_count': result['click_count'],
            'created_at': result['created_at']
        }
    return None

# HTML Templates
HOME_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>URL Shortener</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .header {
            text-align: center;
            color: #333;
            margin-bottom: 30px;
        }
        .form-group {
            margin-bottom: 20px;
        }
        label {
            display: block;
            margin-bottom: 5px;
            font-weight: bold;
            color: #555;
        }
        input[type="url"], input[type="text"] {
            width: 100%;
            padding: 12px;
            border: 2px solid #ddd;
            border-radius: 5px;
            font-size: 16px;
            box-sizing: border-box;
        }
        input[type="url"]:focus, input[type="text"]:focus {
            outline: none;
            border-color: #007bff;
        }
        .btn {
            background-color: #007bff;
            color: white;
            padding: 12px 24px;
            border: none;
            border-radius: 5px;
            cursor: pointer;
            font-size: 16px;
            width: 100%;
        }
        .btn:hover {
            background-color: #0056b3;
        }
        .result {
            margin-top: 20px;
            padding: 15px;
            background-color: #d4edda;
            border: 1px solid #c3e6cb;
            border-radius: 5px;
        }
        .error {
            background-color: #f8d7da;
            border: 1px solid #f5c6cb;
        }
        .short-url {
            font-weight: bold;
            color: #007bff;
            word-break: break-all;
        }
        .stats-link {
            margin-top: 10px;
            font-size: 14px;
        }
        .stats-link a {
            color: #007bff;
            text-decoration: none;
        }
        .api-info {
            margin-top: 30px;
            padding: 20px;
            background-color: #e9ecef;
            border-radius: 5px;
        }
        .api-info h3 {
            margin-top: 0;
        }
        .code {
            background-color: #f8f9fa;
            padding: 10px;
            border-radius: 3px;
            font-family: monospace;
            font-size: 14px;
            margin: 10px 0;
            border-left: 4px solid #007bff;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🔗 URL Shortener</h1>
            <p>Shorten your long URLs quickly and easily</p>
        </div>
        
        <form id="shortenForm">
            <div class="form-group">
                <label for="original_url">Enter your long URL:</label>
                <input type="url" id="original_url" name="original_url" required 
                       placeholder="https://example.com/very/long/url/path">
            </div>
            
            <div class="form-group">
                <label for="custom_code">Custom short code (optional):</label>
                <input type="text" id="custom_code" name="custom_code" 
                       placeholder="mycustomcode" maxlength="20">
            </div>
            
            <button type="submit" class="btn">Shorten URL</button>
        </form>
        
        <div id="result"></div>
        
        <div class="api-info">
            <h3>API Usage</h3>
            <p><strong>Shorten URL:</strong></p>
            <div class="code">POST /api/shorten<br>
            Content-Type: application/json<br>
            {"url": "https://example.com", "custom_code": "optional"}</div>
            
            <p><strong>Get Stats:</strong></p>
            <div class="code">GET /api/stats/&lt;short_code&gt;</div>
        </div>
    </div>

    <script>
        document.getElementById('shortenForm').addEventListener('submit', async function(e) {
            e.preventDefault();
            
            const formData = new FormData(e.target);
            const data = {
                url: formData.get('original_url'),
                custom_code: formData.get('custom_code') || undefined
            };
            
            try {
                const response = await fetch('/api/shorten', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                    },
                    body: JSON.stringify(data)
                });
                
                const result = await response.json();
                const resultDiv = document.getElementById('result');
                
                if (response.ok) {
                    const shortUrl = window.location.origin + '/' + result.short_code;
                    resultDiv.innerHTML = `
                        <div class="result">
                            <h3>✅ URL Shortened Successfully!</h3>
                            <p><strong>Short URL:</strong> <span class="short-url">${shortUrl}</span></p>
                            <p><strong>Original URL:</strong> ${result.original_url}</p>
                            <div class="stats-link">
                                <a href="/stats/${result.short_code}" target="_blank">View Statistics</a>
                            </div>
                        </div>
                    `;
                } else {
                    resultDiv.innerHTML = `
                        <div class="result error">
                            <h3>❌ Error</h3>
                            <p>${result.error}</p>
                        </div>
                    `;
                }
            } catch (error) {
                document.getElementById('result').innerHTML = `
                    <div class="result error">
                        <h3>❌ Error</h3>
                        <p>Network error occurred. Please try again.</p>
                    </div>
                `;
            }
        });
    </script>
</body>
</html>
'''

STATS_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>URL Statistics</title>
    <style>
        body {
            font-family: Arial, sans-serif;
            max-width: 600px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }
        .container {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }
        .header {
            text-align: center;
            color: #333;
            margin-bottom: 30px;
        }
        .stat-item {
            margin-bottom: 15px;
            padding: 10px;
            background-color: #f8f9fa;
            border-radius: 5px;
        }
        .stat-label {
            font-weight: bold;
            color: #555;
        }
        .stat-value {
            color: #007bff;
            word-break: break-all;
        }
        .back-link {
            text-align: center;
            margin-top: 20px;
        }
        .back-link a {
            color: #007bff;
            text-decoration: none;
            font-weight: bold;
        }
        .error {
            background-color: #f8d7da;
            border: 1px solid #f5c6cb;
            padding: 15px;
            border-radius: 5px;
            color: #721c24;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 URL Statistics</h1>
        </div>
        
        {% if stats %}
        <div class="stat-item">
            <div class="stat-label">Short Code:</div>
            <div class="stat-value">{{ stats.short_code }}</div>
        </div>
        
        <div class="stat-item">
            <div class="stat-label">Original URL:</div>
            <div class="stat-value">{{ stats.original_url }}</div>
        </div>
        
        <div class="stat-item">
            <div class="stat-label">Click Count:</div>
            <div class="stat-value">{{ stats.click_count }}</div>
        </div>
        
        <div class="stat-item">
            <div class="stat-label">Created At:</div>
            <div class="stat-value">{{ stats.created_at }}</div>
        </div>
        {% else %}
        <div class="error">
            <h3>❌ URL Not Found</h3>
            <p>The requested short URL does not exist.</p>
        </div>
        {% endif %}
        
        <div class="back-link">
            <a href="/">← Back to Home</a>
        </div>
    </div>
</body>
</html>
'''

# Routes
@app.route('/')
def home():
    """Home page with URL shortening form."""
    return render_template_string(HOME_TEMPLATE)

@app.route('/api/shorten', methods=['POST'])
def api_shorten():
    """API endpoint to shorten URLs."""
    data = request.get_json()
    
    if not data or 'url' not in data:
        return jsonify({'error': 'URL is required'}), 400
    
    original_url = data['url'].strip()
    custom_code = data.get('custom_code', '').strip() or None
    
    # Validate URL
    if not is_valid_url(original_url):
        return jsonify({'error': 'Invalid URL format'}), 400
    
    # Validate custom code
    if custom_code:
        if not re.match(r'^[a-zA-Z0-9_-]+$', custom_code):
            return jsonify({'error': 'Custom code can only contain letters, numbers, hyphens, and underscores'}), 400
        if len(custom_code) > 20:
            return jsonify({'error': 'Custom code must be 20 characters or less'}), 400
    
    short_code, error = store_url(original_url, custom_code)
    
    if error:
        return jsonify({'error': error}), 400
    
    return jsonify({
        'short_code': short_code,
        'original_url': original_url,
        'short_url': f"{request.host_url}{short_code}"
    }), 201

@app.route('/api/stats/<short_code>')
def api_stats(short_code):
    """API endpoint to get URL statistics."""
    stats = get_url_stats(short_code)
    if not stats:
        return jsonify({'error': 'Short URL not found'}), 404
    return jsonify(stats)

@app.route('/stats/<short_code>')
def stats_page(short_code):
    """Web page to display URL statistics."""
    stats = get_url_stats(short_code)
    return render_template_string(STATS_TEMPLATE, stats=stats)

@app.route('/<short_code>')
def redirect_url(short_code):
    """Redirect to original URL."""
    original_url = get_original_url(short_code)
    if not original_url:
        return render_template_string('''
            <div style="text-align: center; margin-top: 50px; font-family: Arial, sans-serif;">
                <h2>❌ URL Not Found</h2>
                <p>The short URL you're looking for doesn't exist.</p>
                <a href="/" style="color: #007bff;">← Go Back Home</a>
            </div>
        '''), 404
    
    return redirect(original_url)

if __name__ == '__main__':
    # Initialize database
    init_db()
    
    # Run the application
    print("🚀 Starting URL Shortener...")
    print("📝 Database: SQLite (urls.db)")
    print("🌐 Access at: http://localhost:5000")
    print("📊 API Documentation available on home page")
    
    app.run(debug=True, host='0.0.0.0', port=5000)