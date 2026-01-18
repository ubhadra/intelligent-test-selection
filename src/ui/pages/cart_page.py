from playwright.sync_api import Page, expect


class CartPage:
    def __init__(self, page: Page):
        self.page = page
        self.title = self.page.locator(".title")
        self.checkout_btn = self.page.locator('[data-test="checkout"]')

    def assert_on_cart(self):
        expect(self.title).to_have_text("Your Cart")

    def checkout(self):
        self.checkout_btn.click()
