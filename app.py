
import re
import requests
import pandas as pd
import plotly.express as px
import streamlit as st
from urllib.parse import urlparse


# ============================================================
# 1. CONFIGURATION - API KEY ONLY HERE
# ============================================================

SERPAPI_API_KEY = "5e47081f74cffef79209e67972343f246072c1a6a311fca45ac885ac80f2701e"

SERPAPI_URL = "https://serpapi.com/search.json"
CURRENCY = "INR"
CURRENCY_SYMBOL = "₹"

# No API key input in the website.
# No sidebar settings.


# ============================================================
# 2. PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="SmartCart AI",
    page_icon="🛒",
    layout="wide",
    initial_sidebar_state="collapsed"
)


# ============================================================
# 3. PREMIUM UI DESIGN
# ============================================================

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}

.stApp {
    background: #f5f7fc;
}

[data-testid="stSidebar"] {
    display: none;
}

header[data-testid="stHeader"] {
    background: transparent;
}

.block-container {
    max-width: 1250px;
    padding-top: 2rem;
    padding-bottom: 3rem;
}

.hero {
    background: linear-gradient(120deg,#172554,#4338ca,#7c3aed);
    padding: 42px;
    border-radius: 22px;
    margin-bottom: 30px;
    color: white;
}

.hero-label {
    color: #c4b5fd;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 2px;
}

.hero h1 {
    color: white !important;
    font-size: 40px;
    font-weight: 800;
    margin: 14px 0;
}

.hero p {
    color: #e0e7ff;
    font-size: 16px;
}

.section-title {
    font-size: 21px;
    font-weight: 800;
    color: #172033;
    margin-top: 28px;
    margin-bottom: 15px;
}

.metric-card {
    background: white;
    border: 1px solid #e7eaf3;
    border-radius: 16px;
    padding: 20px;
    min-height: 115px;
}

.metric-label {
    color: #718096;
    font-size: 12px;
    font-weight: 700;
}

.metric-value {
    color: #172554;
    font-size: 25px;
    font-weight: 800;
    margin-top: 8px;
}

div.stButton > button,
div.stFormSubmitButton > button {
    border-radius: 10px;
    font-weight: 700;
    min-height: 44px;
}

div.stForm {
    background: white;
    padding: 16px;
    border: 1px solid #e7eaf3;
    border-radius: 16px;
}

[data-testid="stVerticalBlockBorderWrapper"] {
    border-radius: 16px;
}

</style>
""", unsafe_allow_html=True)


# ============================================================
# 4. HELPER FUNCTIONS
# ============================================================

def valid_url(url):
    if not isinstance(url, str):
        return False

    try:
        parsed = urlparse(url.strip())
        return (
            parsed.scheme in ("http", "https")
            and bool(parsed.netloc)
        )
    except Exception:
        return False


def get_price(item):
    value = item.get("extracted_price")

    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value) if value > 0 else None

    raw = str(item.get("price") or "")
    cleaned = re.sub(r"[^\d.]", "", raw.replace(",", ""))

    try:
        value = float(cleaned)
        return value if value > 0 else None
    except ValueError:
        return None


def money(value):
    return f"{CURRENCY_SYMBOL}{value:,.2f}"


def get_platform(merchant):
    name = (merchant or "").lower()

    platforms = {
        "Amazon": ["amazon"],
        "Flipkart": ["flipkart"],
        "Meesho": ["meesho"],
        "Croma": ["croma"],
        "Reliance Digital": ["reliance digital", "reliancedigital"]
    }

    for platform, keywords in platforms.items():
        if any(word in name for word in keywords):
            return platform

    return merchant or "Other Seller"


def match_score(title, query):
    query_words = set(re.findall(r"[a-z0-9]+", query.lower()))
    title_words = set(re.findall(r"[a-z0-9]+", title.lower()))

    if not query_words:
        return 0

    return round(
        len(query_words.intersection(title_words))
        / len(query_words) * 100
    )


# ============================================================
# 5. SERPAPI GOOGLE SHOPPING
# ============================================================

def search_products(query):

    params = {
        "engine": "google_shopping",
        "q": query,
        "api_key": SERPAPI_API_KEY,
        "google_domain": "google.co.in",
        "gl": "in",
        "hl": "en"
    }

    try:
        response = requests.get(
            SERPAPI_URL,
            params=params,
            timeout=30
        )

        try:
            data = response.json()
        except ValueError:
            return [], "Invalid response received from SerpApi."

        if not response.ok:
            message = (
                data.get("error", f"HTTP {response.status_code}")
                if isinstance(data, dict)
                else f"HTTP {response.status_code}"
            )
            return [], f"SerpApi error: {message}"

        if not isinstance(data, dict):
            return [], "Unexpected API response."

        if data.get("error"):
            return [], str(data["error"])

        results = data.get("shopping_results", [])

        if not isinstance(results, list):
            return [], "Invalid shopping results."

        products = []
        seen = set()

        for item in results:

            if not isinstance(item, dict):
                continue

            title = str(item.get("title") or "").strip()
            merchant = str(item.get("source") or "").strip()

            price = get_price(item)

            link = str(
                item.get("product_link")
                or item.get("link")
                or ""
            ).strip()

            if not title or not merchant:
                continue

            if price is None or not valid_url(link):
                continue

            duplicate = (
                title.lower(),
                merchant.lower(),
                price
            )

            if duplicate in seen:
                continue

            seen.add(duplicate)

            image = str(item.get("thumbnail") or "")

            if not valid_url(image):
                image = ""

            products.append({
                "title": title,
                "merchant": merchant,
                "platform": get_platform(merchant),
                "price": price,
                "link": link,
                "image": image,
                "rating": item.get("rating"),
                "reviews": item.get("reviews"),
                "delivery": item.get("delivery") or "Not provided",
                "match": match_score(title, query)
            })

        return products, None

    except requests.exceptions.Timeout:
        return [], "Request timed out. Please try again."

    except requests.exceptions.RequestException as error:
        return [], f"Network error: {error}"

    except Exception as error:
        return [], f"Unexpected error: {error}"


# ============================================================
# 6. SESSION STATE
# ============================================================

if "products" not in st.session_state:
    st.session_state.products = []

if "query" not in st.session_state:
    st.session_state.query = ""

if "error" not in st.session_state:
    st.session_state.error = None


# ============================================================
# 7. MAIN WEBSITE HEADER
# ============================================================

st.markdown(
    '<div class="hero">'
    '<div class="hero-label">INTELLIGENT PRODUCT PRICE COMPARISON</div>'
    '<h1>🛒 SmartCart AI</h1>'
    '<p>Search products, compare shopping offers and discover '
    'the lowest available price.</p>'
    '</div>',
    unsafe_allow_html=True
)


# ============================================================
# 8. SEARCH SECTION
# ============================================================

st.markdown(
    '<div class="section-title">🔎 Find Your Product</div>',
    unsafe_allow_html=True
)

with st.form("smartcart_search_form"):

    col1, col2 = st.columns([5, 1.3])

    with col1:
        product_query = st.text_input(
            "Product name",
            placeholder="Example: Samsung Galaxy A07",
            label_visibility="collapsed",
            key="main_product_search"
        )

    with col2:
        search_button = st.form_submit_button(
            "Compare Prices",
            type="primary",
            use_container_width=True
        )

st.caption(
    "Enter the exact brand, model and variant for better results."
)


# ============================================================
# 9. SEARCH ACTION
# ============================================================

if search_button:

    query = product_query.strip()

    if not query:
        st.warning("Please enter a product name.")

        st.session_state.products = []
        st.session_state.query = ""
        st.session_state.error = None

    elif (
        not SERPAPI_API_KEY
        or SERPAPI_API_KEY == "PASTE_YOUR_SERPAPI_KEY_HERE"
    ):
        st.error(
            "Configure your SerpApi key in the Python code."
        )

    else:
        with st.spinner("Searching Google Shopping..."):

            products, error = search_products(query)

        st.session_state.products = products
        st.session_state.query = query
        st.session_state.error = error


# ============================================================
# 10. DISPLAY RESULTS
# ============================================================

products = st.session_state.products
active_query = st.session_state.query
search_error = st.session_state.error

if search_error:
    st.error(search_error)

if active_query:
    st.markdown(f"### Results for: {active_query}")


if products:

    matched = [
        p for p in products
        if p["match"] >= 35
    ]

    review = [
        p for p in products
        if p["match"] < 35
    ]

    if not matched:
        st.warning(
            "Exact product matching could not be confirmed. "
            "Please verify the product variants."
        )
        matched = products
        review = []

    sorted_products = sorted(
        matched,
        key=lambda p: p["price"]
    )

    lowest = sorted_products[0]

    highest = max(
        p["price"] for p in sorted_products
    )

    difference = highest - lowest["price"]


    # ========================================================
    # 11. PRICE OVERVIEW
    # ========================================================

    st.markdown(
        '<div class="section-title">📊 Price Overview</div>',
        unsafe_allow_html=True
    )

    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown(
            f'<div class="metric-card">'
            f'<div class="metric-label">OFFERS FOUND</div>'
            f'<div class="metric-value">{len(matched)}</div>'
            f'</div>',
            unsafe_allow_html=True
        )

    with c2:
        st.markdown(
            f'<div class="metric-card">'
            f'<div class="metric-label">LOWEST PRICE</div>'
            f'<div class="metric-value">{money(lowest["price"])}</div>'
            f'<small>{lowest["merchant"]}</small>'
            f'</div>',
            unsafe_allow_html=True
        )

    with c3:
        st.markdown(
            f'<div class="metric-card">'
            f'<div class="metric-label">PRICE DIFFERENCE</div>'
            f'<div class="metric-value">{money(difference)}</div>'
            f'<small>Highest minus lowest offer</small>'
            f'</div>',
            unsafe_allow_html=True
        )

    st.success(
        f"🏆 Lowest returned offer: {money(lowest['price'])} "
        f"at {lowest['merchant']}."
    )

    st.link_button(
        "Shop Lowest Price ↗",
        lowest["link"],
        key="lowest_price_button"
    )


    # ========================================================
    # 12. MARKETPLACE AVAILABILITY
    # ========================================================

    st.markdown(
        '<div class="section-title">🏬 Marketplace Availability</div>',
        unsafe_allow_html=True
    )

    marketplaces = [
        "Amazon",
        "Flipkart",
        "Meesho",
        "Croma",
        "Reliance Digital"
    ]

    sellers = " ".join(
        p["merchant"].lower() for p in products
    )

    columns = st.columns(5)

    for i, platform in enumerate(marketplaces):

        with columns[i]:

            if platform.lower() in sellers:
                st.success(f"✓ {platform}")
            else:
                st.info(f"— {platform}")

    st.caption(
        "A missing listing means no result was returned for that seller. "
        "It does not mean the seller has no stock."
    )


    # ========================================================
    # 13. PRODUCT FILTER
    # ========================================================

    st.markdown(
        '<div class="section-title">🛍️ Compare Product Offers</div>',
        unsafe_allow_html=True
    )

    seller_options = sorted(
        set(p["merchant"] for p in matched)
    )

    selected_sellers = st.multiselect(
        "Filter by seller",
        options=seller_options,
        default=seller_options,
        key="seller_filter"
    )

    visible_products = [
        p for p in sorted_products
        if p["merchant"] in selected_sellers
    ]


    # ========================================================
    # 14. PRODUCT CARDS
    # ========================================================

    if not visible_products:
        st.info("Select at least one seller.")

    product_columns = st.columns(3)

    for i, product in enumerate(visible_products):

        with product_columns[i % 3]:

            with st.container(border=True):

                if product["image"]:
                    st.image(
                        product["image"],
                        use_container_width=True
                    )

                if product["price"] == lowest["price"]:
                    st.success("🏆 BEST PRICE")

                st.markdown(f"**{product['merchant']}**")

                st.markdown(
                    f"## {money(product['price'])}"
                )

                st.write(product["title"])

                st.caption(
                    f"Keyword match signal: {product['match']}%"
                )

                if product["rating"] is not None:
                    st.caption(
                        f"Rating: {product['rating']} | "
                        f"Reviews: {product['reviews'] or 'Not provided'}"
                    )

                st.caption(
                    f"Delivery: {product['delivery']}"
                )

                st.link_button(
                    "View Product ↗",
                    product["link"],
                    use_container_width=True,
                    key=f"product_button_{i}"
                )


    # ========================================================
    # 15. PRICE CHART
    # ========================================================

    st.markdown(
        '<div class="section-title">📈 Price Comparison Chart</div>',
        unsafe_allow_html=True
    )

    chart_data = pd.DataFrame([
        {
            "Seller": p["merchant"],
            "Price": p["price"],
            "Product": p["title"]
        }
        for p in visible_products
    ])

    if not chart_data.empty:

        fig = px.bar(
            chart_data,
            x="Seller",
            y="Price",
            color="Seller",
            hover_data=["Product"],
            title="Product Prices Across Sellers"
        )

        fig.update_layout(
            plot_bgcolor="white",
            paper_bgcolor="white",
            showlegend=False,
            xaxis_title="Shopping Platform",
            yaxis_title="Price (INR)"
        )

        st.plotly_chart(
            fig,
            use_container_width=True,
            key="price_comparison_chart"
        )


    # ========================================================
    # 16. BUDGET ASSISTANT
    # ========================================================

    st.markdown(
        '<div class="section-title">🤖 Smart Shopping Assistant</div>',
        unsafe_allow_html=True
    )

    budget = st.number_input(
        "Enter your maximum budget (₹)",
        min_value=0.0,
        value=0.0,
        step=500.0,
        key="shopping_budget"
    )

    if st.button(
        "Find Best Offer Within Budget",
        key="budget_button"
    ):

        if budget <= 0:
            st.warning("Enter a valid budget.")

        else:
            affordable = [
                p for p in matched
                if p["price"] <= budget
            ]

            if affordable:

                recommendation = min(
                    affordable,
                    key=lambda p: p["price"]
                )

                st.success(
                    f"Best returned offer: "
                    f"{recommendation['merchant']} — "
                    f"{money(recommendation['price'])}"
                )

                st.link_button(
                    "View Recommended Product ↗",
                    recommendation["link"],
                    key="recommendation_button"
                )

            else:
                st.warning(
                    "No returned offer is within your budget."
                )


    # ========================================================
    # 17. CSV DOWNLOAD
    # ========================================================

    export_data = pd.DataFrame([
        {
            "Product": p["title"],
            "Seller": p["merchant"],
            "Price": p["price"],
            "Currency": CURRENCY,
            "Rating": p["rating"],
            "Product URL": p["link"]
        }
        for p in products
    ])

    st.download_button(
        "⬇ Download Price Comparison CSV",
        data=export_data.to_csv(index=False).encode("utf-8"),
        file_name="smartcart_comparison.csv",
        mime="text/csv",
        key="download_comparison"
    )


    # ========================================================
    # 18. OTHER RESULTS
    # ========================================================

    if review:

        with st.expander("View Other Search Results"):

            st.dataframe(
                pd.DataFrame([
                    {
                        "Product": p["title"],
                        "Seller": p["merchant"],
                        "Price": money(p["price"]),
                        "Match Score": p["match"]
                    }
                    for p in review
                ]),
                use_container_width=True,
                hide_index=True
            )


elif active_query and not search_error:

    st.info(
        "No valid priced Google Shopping results were returned. "
        "Try another product name or model."
    )


else:

    # Empty dashboard state.
    st.markdown(
        '<div style="background:white;'
        'border:1px dashed #cbd5e1;'
        'border-radius:18px;'
        'padding:45px;'
        'text-align:center;'
        'margin-top:25px;">'
        '<div style="font-size:45px;">🛒</div>'
        '<h3 style="color:#172033;">Ready to Compare Prices?</h3>'
        '<p style="color:#64748b;">'
        'Search your favourite product and discover '
        'the lowest available shopping price.'
        '</p>'
        '</div>',
        unsafe_allow_html=True
    )


# ============================================================
# 19. FOOTER
# ============================================================

st.divider()

st.caption(
    "SmartCart AI | Powered by SerpApi Google Shopping. "
    "This application does not directly connect to individual "
    "marketplace APIs. Prices and availability may change. "
    "Verify the seller, product variant and final price before purchasing."
)
