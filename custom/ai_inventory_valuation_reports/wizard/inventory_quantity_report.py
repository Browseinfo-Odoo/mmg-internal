# -*- coding: utf-8 -*-

from odoo import fields, api, models, _
from odoo.exceptions import ValidationError
from .report_utils import XLSXStyleMixin

import base64
import io
import xlsxwriter
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from collections import defaultdict
from xlsxwriter.utility import xl_col_to_name


class InventoryQuantityReport(models.TransientModel, XLSXStyleMixin):
    _name = 'inventory.quantity.report'
    _description = 'Inventory Quantity Report'

    date_type = fields.Selection([('effective', 'Effective Date'),('actual','Actual Date')], 'Filter By', required=True, default='actual')
    start_date = fields.Date(string='Start Date', required=True)
    end_date = fields.Date(string='End Date', required=True)
    file_name = fields.Char(string='File Name')
    data = fields.Binary('Download Report', readonly=True)
    group_by_category = fields.Boolean(string='Group by Category')
    filter_by = fields.Selection([('product', 'Product'), ('category', 'Category')], string='Filter By', default='product')
    warehouse_id = fields.Many2one('stock.warehouse', string='Warehouse', help='Select the warehouse to generate the report for. Leave empty to include all warehouses.')
    product_id = fields.Many2one('product.product', string='Product', required=True, help='Select the product to generate the report for.')
    company_id = fields.Many2one('res.company', string='Company', required=True, default=lambda self: self.env.company)

    @api.constrains('start_date', 'end_date')
    def _check_dates(self):
        for record in self:
            if record.start_date and record.end_date:
                if record.start_date > record.end_date:
                    raise ValidationError(_("End date must be greater than or equal to Start date."))
                if record.end_date > record.start_date + relativedelta(months=3):
                    raise ValidationError(_("The date range cannot exceed 3 months."))

    def action_xlsx_report(self):
        # Create in-memory XLSX file
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})

        self._generate_xlsx_report(workbook, self)
        workbook.close()
        output.seek(0)

        report_name = 'Inventory Valuation.xlsx'
        report_file = output.read()

        # Return downloadable file (in memory)
        self.write({
            'file_name': report_name,
            'data': base64.b64encode(report_file)
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/?model={self._name}&id={self.id}&field=data&filename_field=file_name&download=true',
            'target': 'self',
        }

    def _generate_xlsx_report(self, workbook, wizard):

        #########################################
        # Validations
        #########################################

        if wizard.product_id:
            product = wizard.product_id
        else:
            raise ValidationError(_("Please select a product to generate the report."))

        if wizard.end_date > fields.Date.today():
            raise ValidationError(_("End date cannot be in the future."))

        #########################################
        # Generate Report
        #########################################

        stock_moves_env = self.env['stock.move']

        if wizard.date_type == 'effective':
            search_date_field = 'date'
        else:
            search_date_field = 'actual_date'

        sheet = workbook.add_worksheet("Inventory Valuation Report")
        sheet.set_default_row(24)

        formats = self._get_xlsx_formats(workbook)

        sheet.freeze_panes(6, 1)

        # Quantity columns come from stock.move; the paired *Value* columns come
        # from stock.valuation.layer (see the valuation section below).
        headers = [
            'Date',
            'Opening Qty', 'Opening Value',
            'Incoming Qty', 'Incoming Value',
            'Outgoing Qty', 'Outgoing Value',
            'Adjustments Qty', 'Adjustments Value',
            'Internal Qty', 'Internal Value',
            'Errors', 'Value Error',
            'Closing Qty', 'Closing Value',
        ]

        last_col_letter = xl_col_to_name(len(headers) - 1)
        warehouse_name = f"Warehouse: {wizard.warehouse_id.name}" if wizard.warehouse_id else 'Warehouses: All'

        sheet.merge_range(f'A1:{last_col_letter}1', 'Inventory Quantity & Valuation Report', formats['header'])
        sheet.merge_range(f'A2:{last_col_letter}2', warehouse_name, formats['subheader'])
        sheet.merge_range(f'A3:{last_col_letter}3', f"Product: {product.name}", formats['subheader'])
        sheet.merge_range(f'A4:{last_col_letter}4', f"{search_date_field == 'date' and 'Effective' or 'Actual'} Start Date: {wizard.start_date}", formats['subheader'])
        sheet.merge_range(f'A5:{last_col_letter}5', f"{search_date_field == 'date' and 'Effective' or 'Actual'} End Date: {wizard.end_date}", formats['subheader'])

        # Set column width
        for col in range(len(headers)):
            sheet.set_column(col, col, 18)

        # Set first column to be wider
        sheet.set_column(0, 0, 20)

        for col, title in enumerate(headers):
            sheet.write(5, col, title, formats['label'])

        row = 6

        domain = [
            (search_date_field, '>=', wizard.start_date),
            (search_date_field, '<=', wizard.end_date),
            ('product_id', '=', product.id),
            ('state', '=', 'done'),
        ]

        if wizard.warehouse_id:
            warehouses = wizard.warehouse_id
        else:
            warehouses = self.env['stock.warehouse'].search([('company_id','=',wizard.company_id.id)])

        wh_view_path = wizard.warehouse_id.view_location_id.parent_path if wizard.warehouse_id else ''

        def in_wh(location):
            # True when the location sits under the selected warehouse's view
            # location (location tree, not the stored warehouse_id).
            return bool(wh_view_path) and bool(location) and \
                (location.parent_path or '').startswith(wh_view_path)

        domain_quant_loc, domain_move_in_loc, domain_move_out_loc = product.with_context(warehouse_id=warehouses.ids)._get_domain_locations()

        domain_move_in = domain + domain_move_in_loc
        domain_move_out = domain + domain_move_out_loc

        dates = []
        current_date = wizard.start_date
        while current_date <= wizard.end_date:
            dates.append(current_date)
            current_date += timedelta(days=1)

        totals = {
            'opening_qty': 0.0, 'opening_value': 0.0,
            'received_qty': 0.0, 'received_value': 0.0,
            'sales_qty': 0.0, 'sales_value': 0.0,
            'adjustment_qty': 0.0, 'adjustment_value': 0.0,
            'internal_qty': 0.0, 'internal_value': 0.0,
            'error': 0.0, 'value_error': 0.0,
            'ending_qty': 0.0, 'ending_value': 0.0,
        }

        first_row = True
        last_closing = 0.0
        last_closing_value = 0.0

        stock_moves_in = stock_moves_env.search(domain_move_in)
        stock_moves_out = stock_moves_env.search(domain_move_out)
        stock_moves = stock_moves_in + stock_moves_out

        def dest_usage(line):
            return (line.location_final_id or line.location_dest_id).usage

        def dest_warehouse(line):
            return (line.location_final_id or line.location_dest_id).warehouse_id

        def moves_quantity_on_date(moves, date):
            qty = 0.0
            for move in moves:
                if wizard.date_type == 'effective' and move.date.date() == date:
                    qty += move.quantity
                elif wizard.date_type == 'actual' and move.actual_date == date:
                    qty += move.quantity
            return qty

        usage_internal = ('internal', 'transit')

        def classify_move_bucket(mv):
            # Classify by PHYSICAL stock flow (source -> destination location
            # usage), NOT picking_code. picking_code reflects the document type
            # and is unreliable for returns: in this DB a supplier return is
            # coded 'outgoing' while goods physically come INTO stock, and a
            # customer return is coded 'incoming' while goods go OUT. The
            # location-usage flow (and the SVL value sign) are the ground truth.
            # Use the IMMEDIATE move locations (location_id -> location_dest_id),
            # NOT location_final_id. Stock levels are computed per immediate move
            # leg, so two-step/drop-ship moves (e.g. supplier -> internal ->
            # customer) must be bucketed by their immediate leg to reconcile;
            # using the final location double-counts them into the Errors column.
            src = mv.location_id.usage
            dst = mv.location_dest_id.usage
            src_in = src in usage_internal
            dst_in = dst in usage_internal
            if src_in and dst_in:
                return 'internal'                  # inter-warehouse / location transfer
            if dst_in and not src_in:              # stock ENTERS our locations
                if src in ('inventory', 'scrap'):
                    return 'adjustment'            # inventory count gain / scrap reversal
                return 'incoming'                  # receipt, customer-return-in, production output
            if src_in and not dst_in:              # stock LEAVES our locations
                if dst in ('inventory', 'scrap'):
                    return 'adjustment'            # inventory loss / scrap
                return 'outgoing'                  # delivery, vendor return, production consumption
            return 'adjustment'                    # external<->external / value-only

        incoming_moves = stock_moves.filtered(lambda m: classify_move_bucket(m) == 'incoming')
        outgoing_moves = stock_moves.filtered(lambda m: classify_move_bucket(m) == 'outgoing')
        adjustment_in_moves = stock_moves.filtered(
            lambda m: classify_move_bucket(m) == 'adjustment' and m.location_dest_id.usage in usage_internal)
        adjustment_out_moves = stock_moves.filtered(
            lambda m: classify_move_bucket(m) == 'adjustment' and m.location_id.usage in usage_internal)

        #########################################
        # Valuation (Value) side - from stock.valuation.layer
        #
        # Quantities (above) come from stock.move and can have gaps - that is
        # what the 'Errors' column captures. VALUES come from
        # stock.valuation.layer (SVL), which records EVERY value change,
        # including a revaluation that has no stock move and no actual date.
        #
        # Each SVL is bucketed the same way as its stock move (incoming /
        # outgoing / adjustment / internal). A revaluation SVL has no stock
        # move, so it lands in 'Adjustments Value'.
        # Because SVL is complete, the value side reconciles by construction:
        #   Closing Value = Opening Value + Incoming + Outgoing
        #                   + Adjustments (incl. revaluation) + Internal
        # so there is no value 'error' term.
        #
        # DATING: in 'actual' mode we use the OCA stock_move_actual_date field
        # stock.valuation.layer.actual_date, which already resolves to:
        #   posted journal entry date  ->  stock move actual_date  ->  create_date.
        # This means a revaluation (no move, but a posted entry) is dated by its
        # ACCOUNTING date, exactly like the rest of the system. In 'effective'
        # mode we date by the stock move's posting date (mv.date) so the value
        # lines up with the quantity row, falling back to the journal/creation
        # date for move-less layers.
        #########################################

        ValuationLayer = self.env['stock.valuation.layer']

        # --- Scalable valuation (avoids loading the product's whole history) ---
        # The date basis is always svl.actual_date (the OCA stored field:
        # posted journal entry date -> stock move actual_date -> create_date), so
        # it can be filtered/aggregated directly in SQL. The OPENING value is a
        # single aggregate of every layer dated before the first day; only the
        # layers INSIDE the (max 3-month) window are loaded and bucketed per day.
        # The closing value is then accumulated day by day.
        svl_base = [
            ('product_id', '=', product.id),
            ('company_id', '=', wizard.company_id.id),
        ]
        if wizard.warehouse_id:
            # Only move-linked layers physically in the selected warehouse.
            # (Move-less revaluation layers have no warehouse, so a single-
            # warehouse run naturally excludes them.)
            # Warehouse membership is decided by the location tree (parent_path
            # under the warehouse view location), the same way Odoo selects the
            # moves for the quantities - NOT by the stored location.warehouse_id,
            # which can be stale (e.g. ARCADE STATION/Stock pointing to ARCADIA).
            svl_base += ['|',
                ('stock_move_id.location_id.parent_path', '=like', wh_view_path + '%'),
                ('stock_move_id.location_dest_id.parent_path', '=like', wh_view_path + '%')]

        _open = ValuationLayer._read_group(
            svl_base + [('actual_date', '<', wizard.start_date)], [], ['value:sum'])
        opening_value_total = (_open[0][0] or 0.0) if _open else 0.0

        day_value = defaultdict(lambda: {'incoming': 0.0, 'outgoing': 0.0,
                                         'adjustment': 0.0, 'internal': 0.0})
        day_value_error = defaultdict(float)
        je_check = defaultdict(float)
        categ = product.categ_id.with_company(wizard.company_id)
        valuation_account = categ.property_stock_valuation_account_id
        currency = wizard.company_id.currency_id
        in_range_svls = ValuationLayer.search(
            svl_base + [('actual_date', '>=', wizard.start_date),
                        ('actual_date', '<=', wizard.end_date)])
        for svl in in_range_svls:
            mv = svl.stock_move_id
            # Value-only layers (no quantity change) are always valuation
            # CORRECTIONS - landed cost, vendor-bill price difference, manual
            # revaluation, costing-method change - so they belong in
            # Adjustments regardless of the move they are attached to (all
            # three valuation corrections shown in one column). Only layers
            # that actually move quantity keep their physical bucket.
            if mv and svl.quantity:
                bucket = classify_move_bucket(mv)
            else:
                bucket = 'adjustment'
            day_value[svl.actual_date][bucket] += svl.value

            # Value-side reconciliation flag (the "Value Error" column):
            # value that will NOT tie to the posted general ledger by period.
            # Four cases:
            #   1. the valuation journal entry is not posted (draft/cancelled)
            #   2. the entry is posted in a different month than the stock
            #      move's actual date (move back-dated, JV left in old period)
            #   3. there is no entry at all although the product is valued in
            #      real time (entry deleted)
            #   4. the posted stock entry books a different amount on the
            #      valuation account than the layer (entry edited and reposted)
            am = svl.account_move_id
            if am:
                if am.state != 'posted':
                    day_value_error[svl.actual_date] += svl.value
                elif mv and mv.actual_date and am.date and \
                        (am.date.year, am.date.month) != (mv.actual_date.year, mv.actual_date.month):
                    day_value_error[svl.actual_date] += svl.value
                elif mv and am.stock_move_id == mv:
                    je_check[(am.id, svl.actual_date)] += svl.value
            elif svl.value and categ.property_valuation == 'real_time':
                day_value_error[svl.actual_date] += svl.value

        # Case 4: compare the layer value(s) of each pure stock entry with what
        # the entry books on the product's stock valuation account.
        for (am_id, svl_date), svl_value in je_check.items():
            booked = sum(self.env['account.move'].browse(am_id).line_ids.filtered(
                lambda l: l.account_id == valuation_account and l.product_id == product
            ).mapped('balance'))
            diff = svl_value - booked
            if not currency.is_zero(diff):
                day_value_error[svl_date] += diff

        running_value = opening_value_total

        # --- Company-level moving-average cost by date (AVCO) -------------
        # Internal (inter-warehouse) transfers create no valuation layer and
        # no journal entry, so their value must be COMPUTED for a warehouse-
        # wise report: transferred qty x the product's average cost on that
        # day. The company is on Average (AVCO) costing, so this is the exact
        # company cost Odoo itself uses. It is derived from the SVL
        # ledger by date (nothing is stored) and nets to zero across all
        # warehouses (no GL impact - internal moves never post to the GL).
        comp_base = [('product_id', '=', product.id),
                     ('company_id', '=', wizard.company_id.id)]
        _co = ValuationLayer._read_group(
            comp_base + [('actual_date', '<', wizard.start_date)],
            [], ['value:sum', 'quantity:sum'])
        comp_run_value = (_co[0][0] or 0.0) if _co else 0.0
        comp_run_qty = (_co[0][1] or 0.0) if _co else 0.0
        comp_day = defaultdict(lambda: {'v': 0.0, 'q': 0.0})
        for svl in ValuationLayer.search(
                comp_base + [('actual_date', '>=', wizard.start_date),
                             ('actual_date', '<=', wizard.end_date)]):
            comp_day[svl.actual_date]['v'] += svl.value
            comp_day[svl.actual_date]['q'] += svl.quantity

        # --- Scalable quantity side: one opening stock-level query, then
        # accumulate day by day from the in-range moves. Replaces a per-day
        # _get_actual_date_stock_level call (which scanned the full move
        # history twice per day).
        opening_qty_level = product.with_context(
            warehouse_id=warehouses.ids,
        )._get_actual_date_stock_level(
            from_date=False, to_date=wizard.start_date - timedelta(days=1),
        )[product.id]
        running_qty = opening_qty_level

        # Single-warehouse value is NOT the sum of the warehouse's own layers:
        # internal transfers carry no layer, so value would stay behind in the
        # receiving depot and stations would go negative. Under AVCO the stock
        # in one warehouse is worth its qty x the company average cost, which
        # is also what the Stock / Location report shows.
        if wizard.warehouse_id:
            running_value = opening_qty_level * (comp_run_value / comp_run_qty if comp_run_qty else 0.0)

        # Lot-valuated products (Odoo 18 'lot_valuated', e.g. fuel): every lot
        # has its own average cost, so the warehouse value is the sum over lots
        # of the lot's qty in the warehouse x that lot's average cost on the
        # day - the same basis as stock.quant.value (Stock / Location report).
        lot_mode = bool(wizard.warehouse_id) and product.lot_valuated
        if lot_mode:
            lot_val = defaultdict(float)
            lot_qty = defaultdict(float)
            for lot, vsum, qsum in ValuationLayer._read_group(
                    comp_base + [('actual_date', '<', wizard.start_date)],
                    ['lot_id'], ['value:sum', 'quantity:sum']):
                lot_val[lot.id] += vsum
                lot_qty[lot.id] += qsum
            lot_svl_day = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))
            for svl in ValuationLayer.search(
                    comp_base + [('actual_date', '>=', wizard.start_date),
                                 ('actual_date', '<=', wizard.end_date)]):
                acc = lot_svl_day[svl.actual_date][svl.lot_id.id]
                acc[0] += svl.value
                acc[1] += svl.quantity

            def lot_avg(lot_id):
                return lot_val[lot_id] / lot_qty[lot_id] if lot_qty[lot_id] else 0.0

            MoveLine = self.env['stock.move.line']
            ml_base = [('product_id', '=', product.id), ('state', '=', 'done')]
            wh_like = wh_view_path + '%'
            ml_flows = (
                (['&', ('location_dest_id.parent_path', '=like', wh_like),
                  '!', ('location_id.parent_path', '=like', wh_like)], 1),
                (['&', ('location_id.parent_path', '=like', wh_like),
                  '!', ('location_dest_id.parent_path', '=like', wh_like)], -1),
            )
            lot_wh_qty = defaultdict(float)
            ml_day = defaultdict(list)
            for ml_dom, sign in ml_flows:
                for lot, qsum in MoveLine._read_group(
                        ml_base + ml_dom + [('move_id.actual_date', '<', wizard.start_date)],
                        ['lot_id'], ['quantity_product_uom:sum']):
                    lot_wh_qty[lot.id] += sign * qsum
                for ml in MoveLine.search(
                        ml_base + ml_dom + [('move_id.actual_date', '>=', wizard.start_date),
                                            ('move_id.actual_date', '<=', wizard.end_date)]):
                    ml_day[ml.move_id.actual_date].append(
                        (ml.lot_id.id, sign * ml.quantity_product_uom,
                         classify_move_bucket(ml.move_id) == 'internal'))
            running_value = sum(q * lot_avg(lid) for lid, q in lot_wh_qty.items() if q)

        truein_by_day = defaultdict(float)
        trueout_by_day = defaultdict(float)
        inc_by_day = defaultdict(float)
        out_by_day = defaultdict(float)
        adjin_by_day = defaultdict(float)
        adjout_by_day = defaultdict(float)
        intin_by_day = defaultdict(float)
        intout_by_day = defaultdict(float)
        for m in stock_moves_in:
            truein_by_day[m.actual_date] += m.quantity
        for m in stock_moves_out:
            trueout_by_day[m.actual_date] += m.quantity
        for m in incoming_moves:
            inc_by_day[m.actual_date] += m.quantity
        for m in outgoing_moves:
            out_by_day[m.actual_date] += m.quantity
        for m in adjustment_in_moves:
            adjin_by_day[m.actual_date] += m.quantity
        for m in adjustment_out_moves:
            adjout_by_day[m.actual_date] += m.quantity
        if wizard.warehouse_id:
            for m in stock_moves:
                if classify_move_bucket(m) == 'internal':
                    if in_wh(m.location_dest_id) and not in_wh(m.location_id):
                        intin_by_day[m.actual_date] += m.quantity
                    elif in_wh(m.location_id) and not in_wh(m.location_dest_id):
                        intout_by_day[m.actual_date] += m.quantity

        #########################################
        # Add line for each day in the date range
        #########################################

        for date in dates:
            date_str = date.strftime('%d/%m/%Y')

            # ---- Quantity side (accumulated from the opening stock level) ----
            opening = running_qty
            day_true_net = truein_by_day.get(date, 0.0) - trueout_by_day.get(date, 0.0)
            closing_level = opening + day_true_net
            running_qty = closing_level

            incoming = inc_by_day.get(date, 0.0)
            outgoing = -out_by_day.get(date, 0.0)
            adjustment = adjin_by_day.get(date, 0.0) - adjout_by_day.get(date, 0.0)
            internal = intin_by_day.get(date, 0.0) - intout_by_day.get(date, 0.0)

            error = closing_level - (opening + incoming + outgoing + adjustment + internal)
            closing = opening + incoming + outgoing + adjustment + internal + error

            # ---- Company moving-average cost effective on this day (AVCO) ----
            cd = comp_day.get(date)
            if cd:
                comp_run_value += cd['v']
                comp_run_qty += cd['q']
            avg_cost = comp_run_value / comp_run_qty if comp_run_qty else 0.0

            # ---- Value side (running accumulation from the opening aggregate) ----
            opening_value = running_value
            db = day_value.get(date)
            if db:
                incoming_value = db['incoming']
                outgoing_value = db['outgoing']
                adjustment_value = db['adjustment']
            else:
                incoming_value = outgoing_value = adjustment_value = 0.0
            # Internal-transfer value is COMPUTED (net internal qty x average
            # cost), not read from SVL - internal moves have no layer. It is
            # only non-zero for a single-warehouse run; for "all warehouses"
            # the internal qty already nets to zero, so this stays 0 and the
            # value side still ties to the GL exactly as before.
            internal_value = internal * avg_cost
            value_error = day_value_error.get(date, 0.0)
            if lot_mode:
                for lid, (vsum, qsum) in lot_svl_day.get(date, {}).items():
                    lot_val[lid] += vsum
                    lot_qty[lid] += qsum
                internal_value = 0.0
                for lid, qty, is_internal in ml_day.get(date, ()):
                    lot_wh_qty[lid] += qty
                    if is_internal:
                        internal_value += qty * lot_avg(lid)
            if wizard.warehouse_id:
                # Closing = qty on hand x average cost (per lot for lot-valuated
                # products, else company AVCO). The change in cost of stock
                # already on hand (receipts into other warehouses, move-less
                # revaluations, landed cost) is a valuation correction and
                # lands in Adjustments, so the row still adds up.
                if lot_mode:
                    closing_value = sum(q * lot_avg(lid) for lid, q in lot_wh_qty.items() if q)
                else:
                    closing_value = closing * avg_cost
                adjustment_value = closing_value - (opening_value + incoming_value
                                                    + outgoing_value + internal_value)
                running_value = closing_value
            else:
                running_value += incoming_value + outgoing_value + adjustment_value + internal_value
                closing_value = running_value

            values = [
                date_str,
                opening, opening_value,
                incoming, incoming_value,
                outgoing, outgoing_value,
                adjustment, adjustment_value,
                internal, internal_value,
                error, value_error,
                closing, closing_value,
            ]

            for col, val in enumerate(values):
                fmt = formats['number'] if isinstance(val, (float, int)) else formats['text']
                sheet.write(row, col, val, fmt)

            # opening only for the first date row
            if first_row:
                totals['opening_qty'] = opening
                totals['opening_value'] = opening_value
                first_row = False

            # always remember last closing
            last_closing = closing
            last_closing_value = closing_value

            # sum the flows
            totals['received_qty'] += incoming
            totals['received_value'] += incoming_value
            totals['sales_qty'] += outgoing
            totals['sales_value'] += outgoing_value
            totals['adjustment_qty'] += adjustment
            totals['adjustment_value'] += adjustment_value
            totals['internal_qty'] += internal
            totals['internal_value'] += internal_value
            totals['error'] += error
            totals['value_error'] += value_error

            row += 1

        # after loop, set ending totals to closing of last day
        totals['ending_qty'] = last_closing
        totals['ending_value'] = last_closing_value

        # Totals row (order must match `headers` columns 1..N)
        sheet.write(row, 0, 'Total', formats['label'])
        totals_row = [
            totals['opening_qty'], totals['opening_value'],
            totals['received_qty'], totals['received_value'],
            totals['sales_qty'], totals['sales_value'],
            totals['adjustment_qty'], totals['adjustment_value'],
            totals['internal_qty'], totals['internal_value'],
            totals['error'], totals['value_error'],
            totals['ending_qty'], totals['ending_value'],
        ]
        for i, val in enumerate(totals_row):
            sheet.write(row, i + 1, val, formats['bold_number'])

        # Apply autofilter to the header row and all data
        sheet.autofilter(5, 0, row - 1, len(headers) - 1)
