from playwright.sync_api import Page, expect


class CheckoutPage:
    def __init__(self, page: Page):
        self.page = page

        self.first_name = self.page.locator('[data-test="firstName"]')
        self.last_name = self.page.locator('[data-test="lastName"]')
        self.postal_code = self.page.locator('[data-test="postalCode"]')

        self.continue_btn = self.page.locator('[data-test="continue"]')
        self.finish_btn = self.page.locator('[data-test="finish"]')

        self.complete_header = self.page.locator(".complete-header")

    def fill_info_and_continue(self, first="Upahar", last="Bhadra", zip_code="60601"):
        self.first_name.fill(first)
        self.last_name.fill(last)
        self.postal_code.fill(zip_code)
        self.continue_btn.click()

    def finish_checkout(self):
        self.finish_btn.click()

    def assert_order_complete(self):
        expect(self.complete_header).to_have_text("Thank you for your order!")

# cycle-change (checkout): 2026-01-18 07:40:08

# cycle-change (checkout): 2026-01-18 07:40:25

# cycle-change (checkout): 2026-01-18 07:40:26
