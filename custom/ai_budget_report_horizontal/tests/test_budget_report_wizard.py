from odoo.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestBudgetReportWizard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.plan = cls.env['account.analytic.plan'].create({
            'name': 'Test Plan',
        })
        cls.parent_account = cls.env['account.analytic.account'].create({
            'name': 'Test Entity',
            'plan_id': cls.plan.id,
            'account_role': 'parent',
        })
        cls.child_account = cls.env['account.analytic.account'].create({
            'name': 'Test Product',
            'plan_id': cls.plan.id,
            'account_role': 'child',
        })
        cls.parent_account.sub_account_ids = [(4, cls.child_account.id)]

    def test_wizard_creation(self):
        """Test that the wizard can be created with default values."""
        wizard = self.env['budget.report.wizard'].create({
            'plan_ids': [(6, 0, [self.plan.id])],
        })
        self.assertTrue(wizard.date_from)
        self.assertTrue(wizard.date_to)
        self.assertEqual(wizard.report_type, 'pnl')
        self.assertEqual(wizard.company_id, self.company)

    def test_hierarchy_structure(self):
        """Test that the 3-layer hierarchy is built correctly."""
        wizard = self.env['budget.report.wizard'].create({
            'plan_ids': [(6, 0, [self.plan.id])],
        })
        hierarchy = wizard._get_hierarchy()
        self.assertIn(self.plan, hierarchy)
        self.assertIn(self.parent_account, hierarchy[self.plan])
        self.assertIn(self.child_account, hierarchy[self.plan][self.parent_account])

    def test_analytic_account_roles(self):
        """Test parent/child role assignment and hierarchy level computation."""
        self.assertEqual(self.parent_account.account_role, 'parent')
        self.assertEqual(self.parent_account.hierarchy_level, 0)
        self.assertEqual(self.child_account.account_role, 'child')
        self.assertEqual(self.child_account.hierarchy_level, 1)

    def test_generate_report(self):
        """Test that generating a report produces HTML output."""
        wizard = self.env['budget.report.wizard'].create({
            'plan_ids': [(6, 0, [self.plan.id])],
        })
        result = wizard.action_generate_report()
        self.assertEqual(result['res_model'], 'budget.report.wizard')
        self.assertTrue(wizard.report_data)
