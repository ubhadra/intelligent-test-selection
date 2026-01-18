from playwright.sync_api import Page, expect


class LoginPage:
    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url

        # Locators
        self.username = self.page.locator("#user-name")
        self.password = self.page.locator("#password")
        self.login_btn = self.page.locator("#login-button")
        self.error_box = self.page.locator('[data-test="error"]')

    def open(self):
        self.page.goto(self.base_url)
        expect(self.page).to_have_title("Swag Labs")

    def login(self, user: str, pwd: str):
        self.username.fill(user)
        self.password.fill(pwd)
        self.login_btn.click()
