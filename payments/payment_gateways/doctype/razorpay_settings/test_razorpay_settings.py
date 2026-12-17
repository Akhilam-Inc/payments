# Copyright (c) 2026, Frappe Technologies and Contributors
# See license.txt

from unittest.mock import MagicMock, patch

import frappe
from frappe.tests.utils import FrappeTestCase

from payments.payment_gateways.doctype.razorpay_settings import razorpay_settings
from payments.payment_gateways.doctype.razorpay_settings.razorpay_settings import RazorpaySettings

IGNORE_TEST_RECORD_DEPENDENCIES = ["Boutique", "Account"]


class TestBoutiqueSettings(FrappeTestCase):
	def _settings(self, enabled=1):
		doc = MagicMock(api_key="rzp_test_key", enabled=enabled)
		doc.name = "Bandra"
		doc.get_password.return_value = "secret"
		return doc

	def test_returns_the_boutique_record(self):
		"""Happy Path: the caller gets the keys and record name of its own boutique."""
		with patch.object(frappe, "get_doc", return_value=self._settings()) as get_doc:
			settings = RazorpaySettings.get_settings_for_boutique("Bandra")

		get_doc.assert_called_once_with("Razorpay Settings", "Bandra")
		self.assertEqual(settings, {"api_key": "rzp_test_key", "api_secret": "secret", "doc_name": "Bandra"})

	def test_disabled_boutique_is_rejected(self):
		"""Failure: a disabled boutique cannot take payments."""
		with patch.object(frappe, "get_doc", return_value=self._settings(enabled=0)):
			self.assertRaises(frappe.ValidationError, RazorpaySettings.get_settings_for_boutique, "Bandra")

	def test_unknown_boutique_does_not_fall_back(self):
		"""CRITICAL: a boutique without settings never uses another account's keys."""
		with patch.object(frappe, "get_doc", side_effect=frappe.DoesNotExistError) as get_doc:
			self.assertRaises(frappe.ValidationError, RazorpaySettings.get_settings_for_boutique, "Bandra")
		get_doc.assert_called_once_with("Razorpay Settings", "Bandra")


class TestCreatePaymentLink(FrappeTestCase):
	def _payload(self, amount, hours=24):
		settings = MagicMock(link_expiry_hours=hours)
		with patch.object(razorpay_settings.time, "time", return_value=1_800_000_000):
			RazorpaySettings.create_payment_link(
				settings, amount, "INR", "Customer", "", "", "Test", "Sales Invoice", "SI-0001"
			)
		return settings.client.payment_link.create.call_args.args[0]

	def test_amount_is_exact_in_paise(self):
		"""CRITICAL: 19.99 * 100 is 1998.99... in floating point; the customer owes 1999."""
		for amount, paise in ((19.99, 1999), (1234.56, 123456), (500000, 50000000)):
			self.assertEqual(self._payload(amount)["amount"], paise)

	def test_link_lasts_the_configured_hours(self):
		"""Happy Path: expiry counts from now, not from midnight."""
		self.assertEqual(self._payload(100, hours=2)["expire_by"], 1_800_000_000 + 2 * 3600)
		self.assertEqual(self._payload(100, hours=0)["expire_by"], 1_800_000_000 + 24 * 3600)


class TestCapturePayment(FrappeTestCase):
	def test_job_is_a_no_op_without_a_default_record(self):
		"""Edge Case: the scheduled job does not fail when only boutiques are configured."""
		with (
			patch.object(frappe.db, "exists", return_value=None),
			patch.object(frappe, "get_doc") as get_doc,
		):
			razorpay_settings.capture_payment()
		get_doc.assert_not_called()
