from flask import Flask, render_template_string, jsonify
import asyncio
import aiohttp
from bs4 import BeautifulSoup

app = Flask(__name__)

HEADERS = {"User-Agent": "Mozilla/5.0"}
MAIN_URL = "https://roame.travel/credit-cards/"

async def fetch(session, url):
    async with session.get(url, headers=HEADERS) as resp:
        return await resp.text()

async def fetch_card_links(session, main_url):
    html = await fetch(session, main_url)
    soup = BeautifulSoup(html, "html.parser")
    card_links = []
    for a in soup.select("a.group.block[href*='credit-cards/']"):
        link = a.get("href")
        if link.startswith("/"):
            link = "https://roame.travel" + link
        name_tag = a.find("h3")
        card_links.append({
            "url": link,
            "name": name_tag.text.strip() if name_tag else "Unknown"
        })
    return card_links

async def get_offer_status(session, card):
    try:
        detail_html = await fetch(session, card["url"])
        detail_soup = BeautifulSoup(detail_html, "html.parser")
        
        learn_more = None
        for a in detail_soup.select("a.bg-red1"):
            if "learn more" in a.text.lower():
                learn_more = a.get("href")
        
        if learn_more:
            if learn_more.startswith("/"):
                learn_more = "https://roame.travel" + learn_more
            offer_html = await fetch(session, learn_more)
            page_text = offer_html.lower()
        else:
            page_text = detail_html.lower()
        
        if any(x in page_text for x in ["offer expired", "offer unavailable", "expired"]):
            return "expired"
        return "active"
    except Exception:
        return "error"

async def check_all_cards():
    async with aiohttp.ClientSession() as session:
        cards = await fetch_card_links(session, MAIN_URL)
        tasks = [get_offer_status(session, card) for card in cards]
        statuses = await asyncio.gather(*tasks, return_exceptions=True)
        
        results = []
        for card, status in zip(cards, statuses):
            if isinstance(status, Exception):
                status = "error"
            results.append({
                "name": card["name"],
                "url": card["url"],
                "status": status
            })
        return results

# HTML template (from the artifact above)
HTML_TEMPLATE = '''
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Roame Card Checker</title>
    <style>
        :root {
            --color-background: #fcfcf9;
            --color-surface: #fffffd;
            --color-text: #134252;
            --color-text-secondary: #626c71;
            --color-primary: #21808d;
            --color-primary-hover: #1d7480;
            --color-border: rgba(94, 82, 64, 0.2);
            --color-error: #c0152f;
            --color-success: #21808d;
            --radius-base: 8px;
            --radius-lg: 12px;
            --space-16: 16px;
            --space-24: 24px;
            --font-family-base: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
        }

        @media (prefers-color-scheme: dark) {
            :root {
                --color-background: #1f2121;
                --color-surface: #262828;
                --color-text: #f5f5f5;
                --color-text-secondary: rgba(167, 169, 169, 0.7);
                --color-primary: #32b8c6;
                --color-primary-hover: #2da6b2;
                --color-border: rgba(119, 124, 124, 0.3);
                --color-error: #ff5459;
            }
        }

        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }

        body {
            font-family: var(--font-family-base);
            background: var(--color-background);
            color: var(--color-text);
            padding: var(--space-24);
            line-height: 1.6;
        }

        .container {
            max-width: 900px;
            margin: 0 auto;
        }

        h1 {
            font-size: 32px;
            font-weight: 600;
            margin-bottom: 8px;
            color: var(--color-text);
        }

        .subtitle {
            color: var(--color-text-secondary);
            margin-bottom: 32px;
            font-size: 16px;
        }

        .check-btn {
            background: var(--color-primary);
            color: white;
            border: none;
            padding: 12px 24px;
            font-size: 16px;
            font-weight: 500;
            border-radius: var(--radius-base);
            cursor: pointer;
            transition: background 0.2s;
            margin-bottom: 24px;
        }

        .check-btn:hover:not(:disabled) {
            background: var(--color-primary-hover);
        }

        .check-btn:disabled {
            opacity: 0.5;
            cursor: not-allowed;
        }

        .loading {
            display: none;
            align-items: center;
            gap: 12px;
            margin-bottom: 24px;
            color: var(--color-text-secondary);
        }

        .loading.active {
            display: flex;
        }

        .spinner {
            width: 20px;
            height: 20px;
            border: 3px solid rgba(var(--color-primary), 0.2);
            border-top-color: var(--color-primary);
            border-radius: 50%;
            animation: spin 0.8s linear infinite;
        }

        @keyframes spin {
            to { transform: rotate(360deg); }
        }

        .results {
            display: none;
            margin-top: 24px;
        }

        .results.active {
            display: block;
        }

        .stats {
            display: flex;
            gap: 16px;
            margin-bottom: 24px;
            flex-wrap: wrap;
        }

        .stat-card {
            flex: 1;
            min-width: 150px;
            background: var(--color-surface);
            border: 1px solid var(--color-border);
            border-radius: var(--radius-lg);
            padding: 20px;
        }

        .stat-number {
            font-size: 32px;
            font-weight: 600;
            margin-bottom: 4px;
        }

        .stat-label {
            color: var(--color-text-secondary);
            font-size: 14px;
        }

        .expired-cards {
            background: var(--color-surface);
            border: 1px solid var(--color-border);
            border-radius: var(--radius-lg);
            padding: 24px;
        }

        .expired-cards h2 {
            font-size: 20px;
            margin-bottom: 16px;
            color: var(--color-text);
        }

        .card-item {
            padding: 16px;
            border-bottom: 1px solid var(--color-border);
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 16px;
        }

        .card-item:last-child {
            border-bottom: none;
        }

        .card-name {
            font-weight: 500;
            color: var(--color-text);
            word-break: break-word;
        }

        .card-status {
            display: inline-flex;
            align-items: center;
            padding: 4px 12px;
            border-radius: 20px;
            font-size: 13px;
            font-weight: 500;
            white-space: nowrap;
        }

        .status-expired {
            background: rgba(192, 21, 47, 0.15);
            color: var(--color-error);
            border: 1px solid rgba(192, 21, 47, 0.25);
        }

        .status-active {
            background: rgba(33, 128, 141, 0.15);
            color: var(--color-success);
            border: 1px solid rgba(33, 128, 141, 0.25);
        }

        .status-error {
            background: rgba(167, 169, 169, 0.15);
            color: var(--color-text-secondary);
            border: 1px solid rgba(167, 169, 169, 0.25);
        }

        .card-url {
            color: var(--color-primary);
            text-decoration: none;
            font-size: 13px;
            margin-top: 4px;
            display: block;
        }

        .card-url:hover {
            text-decoration: underline;
        }

        .empty-state {
            text-align: center;
            padding: 40px 20px;
            color: var(--color-text-secondary);
        }

        .error-message {
            background: rgba(192, 21, 47, 0.1);
            border: 1px solid rgba(192, 21, 47, 0.3);
            color: var(--color-error);
            padding: 16px;
            border-radius: var(--radius-base);
            margin-bottom: 24px;
            display: none;
        }

        .error-message.active {
            display: block;
        }
        /* Footer styling */
        .site-footer {
            margin-top: 40px;
            border-top: 1px solid var(--color-border);
            padding-top: 18px;
            color: var(--color-text-secondary);
            font-size: 14px;
        }
        .site-footer .footer-inner {
            max-width: 900px;
            margin: 0 auto;
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 12px;
            padding: 0 8px;
        }
        .site-footer a {
            color: var(--color-primary);
            text-decoration: none;
            font-weight: 600;
        }
        .site-footer a:hover {
            text-decoration: underline;
            color: var(--color-primary-hover);
        }
        @media (max-width: 560px) {
            .site-footer .footer-inner {
                flex-direction: column;
                text-align: center;
                gap: 6px;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header" style="display:flex;align-items:center;gap:12px;margin-bottom:12px;">
            <!-- Roame logo (inline SVG) -->
            <a href="https://roame.travel" target="_blank" rel="noopener noreferrer" aria-label="Roame">
                <svg width="95" height="18" viewBox="0 0 95 18" fill="none" ,xmlns="http://www.w3.org/2000/svg">
<path d="M3.981 3.51287C4.46433 2.70087 5.10233 2.07254 5.895 1.62787C6.707 1.16387 7.664 0.931875 8.766 0.931875V4.35387H7.925C6.62967 4.35387 5.64367 4.68254 4.967 5.33987C4.30967 5.99721 3.981 7.13787 3.981 8.76187V17.1719H0.675V1.19288H3.981V3.51287ZM18.7359 17.4329C17.2279 17.4329 15.8649 17.0945 14.6469 16.4179C13.4289 15.7219 12.4719 14.7552 11.7759 13.5179C11.0799 12.2612 10.7319 10.8112 10.7319 9.16787C10.7319 7.54387 11.0895 6.10354 11.8049 4.84687C12.5202 3.59021 13.4965 2.62354 14.7339 1.94687C15.9712 1.27021 17.3535 0.931875 18.8809 0.931875C20.4082 0.931875 21.7906 1.27021 23.0279 1.94687C24.2652 2.62354 25.2416 3.59021 25.9569 4.84687C26.6722 6.10354 27.0299 7.54387 27.0299 9.16787C27.0299 10.7919 26.6626 12.2322 25.9279 13.4889C25.1932 14.7455 24.1879 15.7219 22.9119 16.4179C21.6552 17.0945 20.2632 17.4329 18.7359 17.4329ZM18.7359 14.5619C19.5865 14.5619 20.3792 14.3589 21.1139 13.9529C21.8679 13.5469 22.4769 12.9379 22.9409 12.1259C23.4049 11.3139 23.6369 10.3279 23.6369 9.16787C23.6369 8.00787 23.4145 7.03154 22.9699 6.23887C22.5252 5.42687 21.9355 4.81787 21.2009 4.41187C20.4662 4.00587 19.6736 3.80287 18.8229 3.80287C17.9722 3.80287 17.1795 4.00587 16.4449 4.41187C15.7295 4.81787 15.1592 5.42687 14.7339 6.23887C14.3085 7.03154 14.0959 8.00787 14.0959 9.16787C14.0959 10.8885 14.5309 12.2225 15.4009 13.1699C16.2902 14.0979 17.4019 14.5619 18.7359 14.5619ZM29.196 9.10987C29.196 7.50521 29.5247 6.08421 30.182 4.84687C30.8587 3.60954 31.7674 2.65254 32.908 1.97587C34.068 1.27987 35.344 0.931875 36.736 0.931875C37.9927 0.931875 39.085 1.18321 40.013 1.68587C40.9604 2.16921 41.7144 2.77821 42.275 3.51287V1.19288H45.61V17.1719H42.275V14.7939C41.7144 15.5479 40.9507 16.1762 39.984 16.6789C39.0174 17.1815 37.9154 17.4329 36.678 17.4329C35.3054 17.4329 34.0487 17.0849 32.908 16.3889C31.7674 15.6735 30.8587 14.6875 30.182 13.4309C29.5247 12.1549 29.196 10.7145 29.196 9.10987ZM42.275 9.16787C42.275 8.06587 42.043 7.10887 41.579 6.29687C41.1344 5.48487 40.5447 4.86621 39.81 4.44087C39.0754 4.01554 38.2827 3.80287 37.432 3.80287C36.5814 3.80287 35.7887 4.01554 35.054 4.44087C34.3194 4.84687 33.72 5.45587 33.256 6.26787C32.8114 7.06054 32.589 8.00787 32.589 9.10987C32.589 10.2119 32.8114 11.1785 33.256 12.0099C33.72 12.8412 34.3194 13.4792 35.054 13.9239C35.808 14.3492 36.6007 14.5619 37.432 14.5619C38.2827 14.5619 39.0754 14.3492 39.81 13.9239C40.5447 13.4985 41.1344 12.8799 41.579 12.0679C42.043 11.2365 42.275 10.2699 42.275 9.16787ZM69.2953 0.931875C70.552 0.931875 71.6733 1.19287 72.6593 1.71487C73.6647 2.23687 74.4477 3.01021 75.0083 4.03487C75.5883 5.05954 75.8783 6.29687 75.8783 7.74687V17.1719H72.6013V8.23987C72.6013 6.80921 72.2437 5.71687 71.5283 4.96287C70.813 4.18954 69.8367 3.80287 68.5993 3.80287C67.362 3.80287 66.376 4.18954 65.6413 4.96287C64.926 5.71687 64.5683 6.80921 64.5683 8.23987V17.1719H61.2913V8.23987C61.2913 6.80921 60.9337 5.71687 60.2183 4.96287C59.503 4.18954 58.5267 3.80287 57.2893 3.80287C56.052 3.80287 55.066 4.18954 54.3313 4.96287C53.616 5.71687 53.2583 6.80921 53.2583 8.23987V17.1719H49.9523V1.19288H53.2583V3.01987C53.7997 2.36254 54.486 1.85021 55.3173 1.48287C56.1487 1.11554 57.038 0.931875 57.9853 0.931875C59.2613 0.931875 60.402 1.20254 61.4073 1.74387C62.4127 2.28521 63.186 3.06821 63.7273 4.09287C64.2107 3.12621 64.9647 2.36254 65.9893 1.80187C67.014 1.22187 68.116 0.931875 69.2953 0.931875ZM94.7302 8.79087C94.7302 9.39021 94.6915 9.93154 94.6142 10.4149H82.4052C82.5018 11.6909 82.9755 12.7155 83.8262 13.4889C84.6768 14.2622 85.7208 14.6489 86.9582 14.6489C88.7368 14.6489 89.9935 13.9045 90.7282 12.4159H94.2952C93.8118 13.8852 92.9322 15.0935 91.6562 16.0409C90.3995 16.9689 88.8335 17.4329 86.9582 17.4329C85.4308 17.4329 84.0582 17.0945 82.8402 16.4179C81.6415 15.7219 80.6942 14.7552 79.9982 13.5179C79.3215 12.2612 78.9832 10.8112 78.9832 9.16787C78.9832 7.52454 79.3118 6.08421 79.9692 4.84687C80.6458 3.59021 81.5835 2.62354 82.7822 1.94687C84.0002 1.27021 85.3922 0.931875 86.9582 0.931875C88.4662 0.931875 89.8098 1.26054 90.9892 1.91787C92.1685 2.57521 93.0868 3.50321 93.7442 4.70187C94.4015 5.88121 94.7302 7.24421 94.7302 8.79087ZM91.2792 7.74687C91.2598 6.52887 90.8248 5.55254 89.9742 4.81787C89.1235 4.08321 88.0698 3.71587 86.8132 3.71587C85.6725 3.71587 84.6962 4.08321 83.8842 4.81787C83.0722 5.53321 82.5888 6.50954 82.4342 7.74687H91.2792Z" fill="#FF2765"/>
                </svg>
            </a>
        </div>
        <h1>Roame Expired Offers Checker</h1>
        <p class="subtitle">Spot expired offers before credit card partners and users get upset.</p>

        <button class="check-btn" onclick="checkCards()">Check All Cards</button>

        <div class="loading" id="loading">
            <div class="spinner"></div>
            <span>Scanning all cards on https://roame.travel/credit-cards... This may take 30 seconds</span>
        </div>

        <div class="error-message" id="error"></div>

        <div class="results" id="results">
            <div class="stats">
                <div class="stat-card">
                    <div class="stat-number" id="totalCards">0</div>
                    <div class="stat-label">Total Cards</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number" style="color: var(--color-error);" id="expiredCount">0</div>
                    <div class="stat-label">Expired</div>
                </div>
                <div class="stat-card">
                    <div class="stat-number" style="color: var(--color-success);" id="activeCount">0</div>
                    <div class="stat-label">Active</div>
                </div>
            </div>

            <div class="expired-cards">
                <h2>Expired Cards</h2>
                <div id="cardList"></div>
            </div>
        </div>
    </div>

    <script>
        async function checkCards() {
            const btn = document.querySelector('.check-btn');
            const loading = document.getElementById('loading');
            const results = document.getElementById('results');
            const error = document.getElementById('error');
            
            btn.disabled = true;
            loading.classList.add('active');
            results.classList.remove('active');
            error.classList.remove('active');

            try {
                const response = await fetch('/api/check-cards');
                
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                
                const data = await response.json();
                
                if (data.error) {
                    throw new Error(data.error);
                }

                displayResults(data);
            } catch (err) {
                error.textContent = `Error: ${err.message}`;
                error.classList.add('active');
            } finally {
                loading.classList.remove('active');
                btn.disabled = false;
            }
        }

        function displayResults(data) {
            const results = document.getElementById('results');
            const cardList = document.getElementById('cardList');
            
            const expired = data.cards.filter(c => c.status === 'expired');
            const active = data.cards.filter(c => c.status === 'active');
            
            document.getElementById('totalCards').textContent = data.cards.length;
            document.getElementById('expiredCount').textContent = expired.length;
            document.getElementById('activeCount').textContent = active.length;

            if (expired.length === 0) {
                cardList.innerHTML = '<div class="empty-state">🎉 No expired cards found!</div>';
            } else {
                cardList.innerHTML = expired.map(card => `
                    <div class="card-item">
                        <div>
                            <div class="card-name">${escapeHtml(card.name)}</div>
                            <a href="${escapeHtml(card.url)}" target="_blank" rel="noopener noreferrer" class="card-url">View Details →</a>
                        </div>
                        <span class="card-status status-${card.status}">${card.status.toUpperCase()}</span>
                    </div>
                `).join('');
            }

            results.classList.add('active');
        }

        function escapeHtml(text) {
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }
    </script>
            <footer class="site-footer">
                <div class="footer-inner">
                    <p>Made by <a href="https://www.linkedin.com/in/gsarthak/" target="_blank" rel="noopener noreferrer">Sarthak Gupta</a></p>
                    <p>Ready to start cooking and shipping at Roame!</p>
                </div>
            </footer>
</body>
</html>
'''

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/check-cards')
def api_check_cards():
    try:
        results = asyncio.run(check_all_cards())
        return jsonify({"cards": results})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

if __name__ == '__main__':
    import os
    port = int(os.environ.get('PORT', 10000))
    app.run(host='0.0.0.0', port=port, debug=True)
