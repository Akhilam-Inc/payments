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


class TestCapturePayment(FrappeTestCase):
	def test_job_is_a_no_op_without_a_default_record(self):
		"""Edge Case: the scheduled job does not fail when only boutiques are configured."""
		with (
			patch.object(frappe.db, "exists", return_value=None),
			patch.object(frappe, "get_doc") as get_doc,
		):
			razorpay_settings.capture_payment()
		get_doc.assert_not_called()
