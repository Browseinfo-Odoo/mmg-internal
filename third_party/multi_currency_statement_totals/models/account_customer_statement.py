from odoo import models, _
from odoo.osv import expression
from odoo.tools import SQL
from collections import defaultdict


class CustomerStatementCustomHandler(models.AbstractModel):
    _name = "account.customer.statement.report.handler"
    _inherit = "account.partner.ledger.report.handler"

    def _dynamic_lines_generator(
        self, report, options, all_column_groups_expression_totals, warnings=None
    ):
        """
        Override to add currency total lines after the general total
        """
        # Call parent to get standard lines
        partner_lines, totals_by_column_group = self._build_partner_lines(
            report, options
        )
        lines = report._regroup_lines_by_name_prefix(
            options,
            partner_lines,
            "_report_expand_unfoldable_line_partner_ledger_prefix_group",
            0,
        )

        # Inject sequence on dynamic lines
        lines = [(0, line) for line in lines]

        # Report total line
        lines.append((0, self._get_report_line_total(options, totals_by_column_group)))

        # Add currency total lines
        currency_total_lines = self._get_currency_total_lines(
            report, options, totals_by_column_group
        )
        for currency_line in currency_total_lines:
            lines.append((0, currency_line))

        return lines

    def _build_partner_lines(self, report, options, level_shift=0):
        """
        Override to add amount_currency totals grouped by currency
        """
        # Call parent to get standard logic
        lines, totals_by_column_group = super()._build_partner_lines(
            report, options, level_shift=level_shift
        )

        # Add amount_currency totals grouped by currency
        currency_totals = self._get_amount_currency_totals(report, options)

        for column_group_key in totals_by_column_group:
            totals_by_column_group[column_group_key]["amount_currency_by_currency"] = (
                currency_totals.get(column_group_key, {})
            )

        return lines, totals_by_column_group

    def _get_amount_currency_totals(self, report, options):
        """
        Query to get amount_currency totals grouped by currency
        Returns: {column_group_key: {currency_id: {name, symbol, amount_currency}}}
        """
        currency_totals = {}
        company_currency = self.env.company.currency_id

        for (
            column_group_key,
            column_group_options,
        ) in report._split_options_per_column_group(options).items():
            currency_totals[column_group_key] = {}

            # Build query to aggregate amount_currency by currency_id
            query = report._get_report_query(column_group_options, "from_beginning")

            amount_currency_query = SQL(
                """
                SELECT
                    account_move_line.currency_id,
                    SUM(account_move_line.amount_currency) AS amount_currency
                FROM %(table_references)s
                WHERE %(search_condition)s
                AND account_move_line.currency_id IS NOT NULL
                AND account_move_line.currency_id != %(company_currency_id)s
                GROUP BY account_move_line.currency_id
                """,
                table_references=query.from_clause,
                search_condition=query.where_clause,
                company_currency_id=company_currency.id,
            )

            self._cr.execute(amount_currency_query)
            results = self._cr.dictfetchall()

            for row in results:
                currency_id = row["currency_id"]
                amount = row["amount_currency"] or 0.0

                if currency_id and amount != 0:
                    currency = self.env["res.currency"].browse(currency_id)
                    currency_totals[column_group_key][currency_id] = {
                        "name": currency.name,
                        "symbol": currency.symbol,
                        "amount_currency": amount,
                    }

        return currency_totals

    def _get_currency_total_lines(self, report, options, totals_by_column_group):
        """
        Generates currency total lines to display in the report
        """
        lines = []
        company_currency = self.env.company.currency_id

        for column_group_key, totals in totals_by_column_group.items():
            currency_totals = totals.get("amount_currency_by_currency", {})

            for currency_id, currency_data in currency_totals.items():
                amount = currency_data["amount_currency"]
                currency_name = currency_data["name"]
                currency_symbol = currency_data["symbol"]

                # Create a line for each currency
                line = {
                    "id": report._get_generic_line_id(
                        None, None, markup=f"currency_total_{currency_id}"
                    ),
                    "name": _(f"Total ({currency_name})"),
                    "level": 2,  # Indented level to display as subtotal
                    "columns": self._build_currency_columns(
                        report,
                        options,
                        column_group_key,
                        currency_id,
                        amount,
                        currency_name,
                    ),
                    "class": "total_currency_line",
                }
                lines.append(line)

        return lines

    def _build_currency_columns(
        self, report, options, column_group_key, currency_id, amount, currency_name
    ):
        """
        Builds columns for the currency total line
        Only shows the total in the amount_currency column
        """
        columns = []
        currency = self.env["res.currency"].browse(currency_id)

        for column in options["columns"]:
            if column["column_group_key"] != column_group_key:
                columns.append(report._build_column_dict(None, column, options=options))
                continue

            col_expr_label = column["expression_label"]

            # Only show value in amount_currency, leave the rest empty
            if col_expr_label == "amount_currency":
                columns.append(
                    report._build_column_dict(
                        amount, column, options=options, currency=currency
                    )
                )
            else:
                columns.append(report._build_column_dict(None, column, options=options))

        return columns
