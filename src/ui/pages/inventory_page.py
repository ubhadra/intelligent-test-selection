from playwright.sync_api import Page, expect


class InventoryPage:
    def __init__(self, page: Page):
        self.page = page

        self.title = self.page.locator(".title")
        self.cart_link = self.page.locator(".shopping_cart_link")
        self.cart_badge = self.page.locator(".shopping_cart_badge")
        self.sort_dropdown = self.page.locator('[data-test="product_sort_container"]')

        # Example product: Backpack
        self.add_backpack_btn = self.page.locator('[data-test="add-to-cart-sauce-labs-backpack"]')

    def assert_on_inventory(self):
        expect(self.title).to_have_text("Products")

    def add_backpack_to_cart(self):
        self.add_backpack_btn.click()

    def assert_cart_badge(self, count: str):
        expect(self.cart_badge).to_have_text(count)

    def go_to_cart(self):
        self.cart_link.click()

    def sort_by_low_to_high(self):
        # value for "Price (low to high)" is "lohi"
        self.sort_dropdown.select_option("lohi")

    def get_all_prices(self):
        price_elements = self.page.locator(".inventory_item_price")
        prices_text = price_elements.all_text_contents()
        prices = [float(p.replace("$", "").strip()) for p in prices_text]
        return prices
