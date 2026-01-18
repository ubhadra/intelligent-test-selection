import pytest


from src.core.config import get_base_url, get_standard_user, get_locked_user, get_password

from src.ui.pages.login_page import LoginPage
from src.ui.pages.inventory_page import InventoryPage
from src.ui.pages.cart_page import CartPage
from src.ui.pages.checkout_page import CheckoutPage

# ✅ applies to ALL tests in this module
pytestmark = [pytest.mark.regression, pytest.mark.full_regression]





@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.login
# ✅ TEST CASE 1: Valid Login
def test_01_valid_login_shows_products(page):
    login = LoginPage(page, get_base_url())
    login.open()
    login.login(get_standard_user(), get_password())

    inventory = InventoryPage(page)
    inventory.assert_on_inventory()



@pytest.mark.regression
@pytest.mark.login
# ✅ TEST CASE 2: Locked User Login Negative Case
def test_02_locked_user_login_shows_error(page):
    login = LoginPage(page, get_base_url())
    login.open()
    login.login(get_locked_user(), get_password())

    # Verify error appears
    assert login.error_box.is_visible()

@pytest.mark.regression
@pytest.mark.cart
# ✅ TEST CASE 3: Add to Cart
def test_03_add_to_cart_updates_badge(page):
    login = LoginPage(page, get_base_url())
    login.open()
    login.login(get_standard_user(), get_password())

    inventory = InventoryPage(page)
    inventory.assert_on_inventory()

    inventory.add_backpack_to_cart()
    inventory.assert_cart_badge("1")



@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.checkout
# ✅ TEST CASE 4: Full Checkout End-to-End
def test_04_checkout_complete_flow(page):
    login = LoginPage(page, get_base_url())
    login.open()
    login.login(get_standard_user(), get_password())

    inventory = InventoryPage(page)
    inventory.assert_on_inventory()

    inventory.add_backpack_to_cart()
    inventory.assert_cart_badge("1")

    inventory.go_to_cart()
    cart = CartPage(page)
    cart.assert_on_cart()
    cart.checkout()

    checkout = CheckoutPage(page)
    checkout.fill_info_and_continue()
    checkout.finish_checkout()
    checkout.assert_order_complete()

@pytest.mark.regression
@pytest.mark.sorting
# ✅ TEST CASE 5: Sort Price Low to High
def test_05_sort_low_to_high(page):
    login = LoginPage(page, get_base_url())
    login.open()
    login.login(get_standard_user(), get_password())

    inventory = InventoryPage(page)
    inventory.assert_on_inventory()

    inventory.sort_by_low_to_high()
    prices = inventory.wait_for_low_to_high_sorted()

    assert prices == sorted(prices), f"Prices are not sorted: {prices}"

