"""
Automated Test Suite for SAHAJ OS v2.0
Validates:
1. Pydantic Schemas (FormulateRequest, FormulationResult, IngredientItem)
2. Water-Compensation Physics (1.6x - 1.8x Evaporation & Capillary Uptake Law)
3. Chemistry Fallback Engine & Botanical Centroid Mapping
4. Flask REST API Endpoints (GET /, POST /api/formulate, POST /api/chat, GET/POST /api/telemetry, GET /api/certificate)
5. Unit Economics Benchmark (₹7.65/L) & Environmental Savings
"""

import unittest
import json
from pydantic import ValidationError
from app import (
    app,
    FormulateRequest,
    FormulationResult,
    IngredientItem,
    deterministic_formulate,
    get_water_compensation_ratio,
    ask_sahaj_copilot
)

class TestSahajOS(unittest.TestCase):

    def setUp(self):
        self.client = app.test_client()
        self.client.testing = True

    # -------------------------------------------------------------------------
    # 1. PYDANTIC SCHEMA VALIDATION TESTS
    # -------------------------------------------------------------------------
    def test_formulate_request_validation_valid(self):
        req = FormulateRequest(hex_color="#ffff00", target_volume_ml=100.0, fabric_type="cotton")
        self.assertEqual(req.hex_color, "#FFFF00")
        self.assertEqual(req.target_volume_ml, 100.0)
        self.assertEqual(req.fabric_type, "Cotton")

    def test_formulate_request_validation_invalid_hex(self):
        with self.assertRaises(ValidationError):
            FormulateRequest(hex_color="invalid-hex", target_volume_ml=50.0, fabric_type="Cotton")

    def test_formulate_request_validation_volume_bounds(self):
        # Under 50 ml
        with self.assertRaises(ValidationError):
            FormulateRequest(hex_color="#FFFF00", target_volume_ml=20.0, fabric_type="Cotton")
        # Over 1000 ml
        with self.assertRaises(ValidationError):
            FormulateRequest(hex_color="#FFFF00", target_volume_ml=1500.0, fabric_type="Cotton")

    def test_formulate_request_validation_invalid_fabric(self):
        with self.assertRaises(ValidationError):
            FormulateRequest(hex_color="#FFFF00", target_volume_ml=50.0, fabric_type="Polyester")

    # -------------------------------------------------------------------------
    # 2. WATER COMPENSATION PHYSICS & THERMODYNAMICS
    # -------------------------------------------------------------------------
    def test_water_compensation_ratios(self):
        cotton_ratio = get_water_compensation_ratio("Cotton")
        silk_ratio = get_water_compensation_ratio("Silk")
        khadi_ratio = get_water_compensation_ratio("Khadi")

        self.assertAlmostEqual(cotton_ratio, 1.72, places=2)
        self.assertAlmostEqual(silk_ratio, 1.65, places=2)
        self.assertAlmostEqual(khadi_ratio, 1.78, places=2)

    def test_water_compensation_physics_bounds(self):
        # Across multiple volume scales and fabrics, input water must strictly be 1.6x - 1.8x of target yield
        test_cases = [
            ("#FFFF00", 50.0, "Cotton"),
            ("#C2185B", 100.0, "Silk"),
            ("#1A237E", 250.0, "Khadi"),
            ("#B71C1C", 500.0, "Cotton"),
            ("#5A3E2B", 1000.0, "Khadi")
        ]
        for hex_code, volume, fabric in test_cases:
            result = deterministic_formulate(hex_code, volume, fabric)
            ratio = result.total_input_water_ml / result.target_volume_ml
            self.assertGreaterEqual(ratio, 1.60, f"Water ratio {ratio} below 1.6x for {fabric}")
            self.assertLessEqual(ratio, 1.80, f"Water ratio {ratio} above 1.8x for {fabric}")
            self.assertIn("Compensated", result.water_loss_explanation)

    # -------------------------------------------------------------------------
    # 3. UNIT ECONOMICS & ENVIRONMENTAL IMPACT
    # -------------------------------------------------------------------------
    def test_unit_economics_costing(self):
        # Benchmark is ₹7.65 per Liter (₹0.00765 per ml)
        res_50 = deterministic_formulate("#FFFF00", 50.0, "Cotton")
        self.assertAlmostEqual(res_50.batch_cost_inr, 0.38, delta=0.05)

        res_1000 = deterministic_formulate("#FFFF00", 1000.0, "Cotton")
        self.assertAlmostEqual(res_1000.batch_cost_inr, 7.65, delta=0.1)

    def test_sustainability_water_savings(self):
        # Closed-loop SAHAJ OS saves significant water vs traditional open artisanal vat (16x target volume)
        res = deterministic_formulate("#FFFF00", 100.0, "Cotton")
        self.assertGreater(res.water_saved_vs_traditional_ml, 1000.0)

    # -------------------------------------------------------------------------
    # 4. HARDWARE DOSING BILL OF MATERIALS
    # -------------------------------------------------------------------------
    def test_hardware_dosing_methods(self):
        res = deterministic_formulate("#C2185B", 50.0, "Cotton")
        methods = {ing.dosing_method for ing in res.ingredients}
        self.assertIn("TOP_INTEGRATED_SCALE", methods, "Solid botanicals must use top scale")
        self.assertIn("AUTO_PERISTALTIC_PUMP", methods, "Liquids must use peristaltic pump")

        # Check units
        for ing in res.ingredients:
            if ing.dosing_method == "TOP_INTEGRATED_SCALE":
                self.assertEqual(ing.unit, "g")
            elif ing.dosing_method == "AUTO_PERISTALTIC_PUMP":
                self.assertEqual(ing.unit, "ml")

    # -------------------------------------------------------------------------
    # 5. REST API ENDPOINTS
    # -------------------------------------------------------------------------
    def test_api_index_page(self):
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"SAHAJ OS", response.data)
        self.assertIn(b"THERMAL SAFETY GRID", response.data)
        self.assertIn(b"800 RPM", response.data)

    def test_api_formulate_success(self):
        payload = {
            "hex_color": "#FFFF00",
            "target_volume_ml": 100.0,
            "fabric_type": "Cotton"
        }
        response = self.client.post('/api/formulate', data=json.dumps(payload), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertEqual(data["hex_color"], "#FFFF00")
        self.assertEqual(data["fabric_type"], "Cotton")
        self.assertEqual(data["target_volume_ml"], 100.0)
        self.assertGreaterEqual(data["total_input_water_ml"], 160.0)
        self.assertLessEqual(data["total_input_water_ml"], 180.0)
        self.assertIn("ingredients", data)

    def test_api_formulate_invalid(self):
        payload = {
            "hex_color": "not-a-color",
            "target_volume_ml": 2000.0,
            "fabric_type": "Nylon"
        }
        response = self.client.post('/api/formulate', data=json.dumps(payload), content_type='application/json')
        self.assertEqual(response.status_code, 400)
        data = json.loads(response.data)
        self.assertEqual(data["status"], "INVALID_REQUEST")

    def test_api_chat_copilot(self):
        payload = {
            "message": "Why is water compensated by 1.7x?",
            "active_batch": {
                "shade_name": "Sacred Marigold Solar Ochre",
                "target_temperature_celsius": 82.0
            }
        }
        response = self.client.post('/api/chat', data=json.dumps(payload), content_type='application/json')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn("reply", data)
        self.assertIn("water", data["reply"].lower())

    def test_api_telemetry_get_and_post(self):
        # 1. GET telemetry records
        res_get = self.client.get('/api/telemetry')
        self.assertEqual(res_get.status_code, 200)
        data_get = json.loads(res_get.data)
        self.assertIn("records", data_get)

        # 2. POST new telemetry record
        new_record = {
            "batch_id": "BATCH-TEST-999",
            "shade_name": "Sacred Marigold Solar Ochre",
            "fabric": "Cotton",
            "target_yield_ml": 50.0,
            "input_water_ml": 86.0,
            "water_saved_ml": 714.0,
            "batch_cost_inr": 0.38,
            "energy_kwh": 0.12
        }
        res_post = self.client.post('/api/telemetry', data=json.dumps(new_record), content_type='application/json')
        self.assertEqual(res_post.status_code, 201)
        data_post = json.loads(res_post.data)
        self.assertEqual(data_post["status"], "SUCCESS")
        self.assertEqual(data_post["record"]["batch_id"], "BATCH-TEST-999")
        self.assertEqual(data_post["record"]["status"], "CERTIFIED_ZERO_TOXIC")

    def test_api_certificate_generation(self):
        # Test text certificate download
        response = self.client.get('/api/certificate/BATCH-TEST-999')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"ZERO-TOXIC-RUNOFF SUSTAINABILITY CERTIFICATE", response.data)
        self.assertIn(b"BATCH-TEST-999", response.data)
        self.assertIn(b"800 RPM", response.data)

        # Test JSON format
        res_json = self.client.get('/api/certificate/BATCH-TEST-999?format=json')
        self.assertEqual(res_json.status_code, 200)
        data = json.loads(res_json.data)
        self.assertEqual(data["compliance"], "OECD_301B_ZERO_TOXIC")
        self.assertEqual(data["certificate"]["batch_id"], "BATCH-TEST-999")

if __name__ == '__main__':
    unittest.main()
