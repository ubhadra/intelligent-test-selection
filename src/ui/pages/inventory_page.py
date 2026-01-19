import time
from playwright.sync_api import Page, expect


# cycle change: inventory sorting updated

class InventoryPage:
    def __init__(self, page: Page):
        self.page = page

        self.title = self.page.locator(".title")
        self.cart_link = self.page.locator(".shopping_cart_link")
        self.cart_badge = self.page.locator(".shopping_cart_badge")
        # ✅ Robust locator: supports data-test OR class-based select
        self.sort_dropdown = self.page.locator(
            'select[data-test="product_sort_container"], select.product_sort_container'
        )


        # Example product: Backpack
        self.add_backpack_btn = self.page.locator('[data-test="add-to-cart-sauce-labs-backpack"]')

    def wait_until_ready(self):
        # Wait for Products title + at least 1 product tile
        expect(self.title).to_have_text("Products")
        expect(self.page.locator(".inventory_item")).to_have_count(6)
        expect(self.sort_dropdown).to_be_visible()


    def assert_on_inventory(self):
        self.wait_until_ready()


    def add_backpack_to_cart(self):
        self.add_backpack_btn.click()

    def assert_cart_badge(self, count: str):
        expect(self.cart_badge).to_have_text(count)

    def go_to_cart(self):
        self.cart_link.click()

    def sort_by_low_to_high(self):
        self.wait_until_ready()
        self.sort_dropdown.scroll_into_view_if_needed()

        # Try by value first
        try:
            self.sort_dropdown.select_option(value="lohi")
        except Exception:
            # fallback by label (more stable on some runs)
            self.sort_dropdown.select_option(label="Price (low to high)")

        # Confirm selected
        expect(self.sort_dropdown).to_have_value("lohi")


    def wait_for_low_to_high_sorted(self, timeout_ms: int = 2000):
        """
        Wait until prices become sorted low-to-high.
        This makes the test stable for real-time client demos.
        """
        end_time = time.time() + (timeout_ms / 1000)

        while time.time() < end_time:
            prices = self.get_all_prices()
            if prices == sorted(prices):
                return prices
            self.page.wait_for_timeout(200)

        # Final attempt (even if not sorted, return what we got)
        return self.get_all_prices()



    def get_all_prices(self):
        price_elements = self.page.locator(".inventory_item_price")
        prices_text = price_elements.all_text_contents()
        prices = [float(p.replace("$", "").strip()) for p in prices_text]
        return prices

# cycle-change (inventory): 2026-01-18 07:39:53

# cycle-change (inventory): 2026-01-18 07:40:21
