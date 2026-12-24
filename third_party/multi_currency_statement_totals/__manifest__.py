{
    "name": "Multi-Currency Statement Totals",
    "version": "18.0.0.0.2",
    "summary": "Add per-currency subtotals to the Customer Statement report, with no conversion applied",
    "description": """
        This module extends Odoo's standard Customer Statement report to add
        extra subtotal lines showing each customer's balance broken down by
        original transaction currency, with no currency conversion applied.

        After the standard report total, the module allows you to:

        - See one extra total line per foreign currency found in the
          customer's transactions, labeled "Total (Currency Name)"
        - View each subtotal as the exact sum of the original amount_currency
          for that currency, with no exchange rate or rounding applied
        - Skip currencies that match the company currency, since they are
          already covered by the standard columns
        - Keep the regular Debit, Credit and Balance columns and totals
          working exactly as before, with the new lines only adding
          information alongside them

        This functionality is especially useful for companies invoicing
        customers in foreign currencies and for collections teams who need to
        know, at a glance, how much is owed in each currency.
    """,
    "images": ["static/description/banner.png"],
    "author": "UnlimitSoft",
    "maintainer": "UnlimitSoft",
    "website": "https://www.unlimitsoft.com.do/",
    "license": "LGPL-3",
    "category": "Accounting",
    "currency": "USD",
    "price": "0.00",
    "depends": ["account_reports"],
    "data": [],
    "application": False,
    "installable": True,
}
