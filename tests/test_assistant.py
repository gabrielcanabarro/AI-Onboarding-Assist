import unittest
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from unittest.mock import patch
import assistant

NOW = datetime(2027, 1, 1, tzinfo=timezone.utc)

def event(**updates):
    value = {
        "id": "abc123", "status": "confirmed", "summary": "Example x Onboarding",
        "organizer": {"email": "manager@example.org"},
        "created": NOW.isoformat(),
        "start": {"dateTime": (NOW + timedelta(days=1)).isoformat()},
        "description": "Invitee: Example Contact (contact@company.example)",
        "attendees": [{"email": "manager@example.org"}, {"email": "contact@company.example"}]
    }
    value.update(updates)
    return value

def parse(e):
    return assistant.parse_booking(e, organizer_email="manager@example.org",
                                   internal_domains={"example.org"}, now=NOW)

class Tests(unittest.TestCase):
    def test_invitee(self):
        self.assertEqual(parse(event()).customer_email, "contact@company.example")
    def test_explicit_account_wins(self):
        e = event(description="Invitee: Example (contact@company.example)\nIn case: please write the main email on your Example SaaS account.: billing@company.example")
        self.assertEqual(parse(e).customer_email, "billing@company.example")
    def test_single_guest_fallback(self):
        self.assertEqual(parse(event(description="")).customer_email, "contact@company.example")
    def test_ambiguous_guests(self):
        self.assertIsNone(parse(event(description="", attendees=[
            {"email": "first@company.example"}, {"email": "second@company.example"}])))
    def test_cancelled_and_group(self):
        self.assertIsNone(parse(event(status="cancelled")))
        self.assertIsNone(parse(event(summary="Group onboarding")))
        self.assertIsNone(parse(event(summary="Webinar onboarding")))
    def test_non_onboarding_and_recurring(self):
        self.assertIsNone(parse(event(summary="Sales call")))
        self.assertIsNone(parse(event(recurringEventId="series")))
    def test_past_and_all_day(self):
        self.assertIsNone(parse(event(start={"dateTime": NOW.isoformat()})))
        self.assertIsNone(parse(event(start={"date": "2027-01-02"})))
    def test_other_organizer(self):
        self.assertIsNone(parse(event(organizer={"email": "someone@company.example"})))
    def test_internal_email_ignored(self):
        self.assertIsNone(parse(event(description="Invitee: Manager (manager@example.org)", attendees=[{"email":"manager@example.org"}])))
    def test_exact_crm_match(self):
        row = {"email":"CONTACT@COMPANY.EXAMPLE","package":["Pro","Add-on"],"sales_impact":"Target CIOs","company":"Fictional Co"}
        result = assistant.exact_record([row], "contact@company.example")
        self.assertEqual(result.package, "Pro, Add-on")
        self.assertEqual(result.sales_impact, "Target CIOs")
        self.assertIsNone(assistant.exact_record([row], "another@company.example"))
    def test_duplicate_crm_records_fail_closed(self):
        row = {"email":"contact@company.example"}
        with self.assertRaises(assistant.ApiError):
            assistant.exact_record([row,row], "contact@company.example")
    def test_generic_domain(self):
        self.assertIsNone(assistant.domain_from_email("person@gmail.com"))
        self.assertEqual(assistant.domain_from_email("person@company.example"), "company.example")
    def test_marker_deterministic(self):
        a = parse(event())
        b = parse(event(start={"dateTime": (NOW+timedelta(days=2)).isoformat()}))
        self.assertEqual(a.marker, b.marker)
        self.assertNotEqual(a.marker, parse(event(id="different")).marker)
    def test_missing_crm_report(self):
        _, _, body = assistant.render(parse(event()), None, ZoneInfo("America/Sao_Paulo"), "ICP: hipótese", [])
        self.assertIn("purchase motivation not identified", body)
        self.assertIn(parse(event()).marker, body)
    def test_response_parser(self):
        text, urls = assistant.response_text({"status":"completed","output":[{"type":"message","content":[{"type":"output_text","text":"fact","annotations":[{"type":"url_citation","url":"https://company.example"}]}]}]})
        self.assertEqual(text, "fact")
        self.assertEqual(urls, ["https://company.example"])
    def test_research_and_private_analysis_are_separated(self):
        intelligence = object.__new__(assistant.Intelligence)
        with patch.object(intelligence, "ask", return_value=("ok", [])) as call:
            intelligence.research("company.example","Fictional")
            self.assertTrue(call.call_args.kwargs["web"])
            self.assertNotIn("private_note",call.call_args.args[1])
            intelligence.guidance("public fact","private_note","Pro Annual")
            self.assertFalse(call.call_args.kwargs.get("web",False))
            self.assertIn("private_note",call.call_args.args[1])
    def test_crm_no_fuzzy_match(self):
        settings = {"CRM_API_URL":"https://crm.example/customers","CRM_API_TOKEN":"dummy",
                    "CRM_ITEMS_PATH":"customer"}
        with patch.dict(assistant.os.environ, settings, clear=True):
            crm = assistant.CRM("api")
            with patch("assistant.request_json",return_value={"customer":{"email":"wrong@company.example"}}):
                self.assertIsNone(crm.lookup("contact@company.example"))
    def test_generic_get_adapter_and_nested_mapping(self):
        settings = {"CRM_API_URL":"https://crm.example/search","CRM_API_TOKEN":"dummy",
                    "CRM_AUTH_HEADER":"X-API-Key","CRM_AUTH_SCHEME":"none","CRM_EMAIL_PARAM":"search",
                    "CRM_ITEMS_PATH":"data.records","CRM_FIELD_MAP":'{"email":"properties.email","company":"properties.company","sales_impact":"notes.0"}'}
        response = {"data":{"records":[{"properties":{"email":"contact@company.example","company":"Fictional"}, "notes":["Needs better handoff"]}]}}
        with patch.dict(assistant.os.environ,settings,clear=True), patch("assistant.request_json",return_value=response) as req:
            record = assistant.CRM("api").lookup("contact@company.example")
            self.assertEqual(record.company,"Fictional")
            self.assertEqual(record.sales_impact,"Needs better handoff")
            self.assertIn("search=contact%40company.example",req.call_args.args[1])
            self.assertEqual(req.call_args.kwargs["extra_headers"],{"X-API-Key":"dummy"})
            self.assertIsNone(req.call_args.kwargs["payload"])
    def test_generic_post_adapter(self):
        settings = {"CRM_API_URL":"https://crm.example/search","CRM_API_TOKEN":"dummy",
                    "CRM_API_METHOD":"POST","CRM_ITEMS_PATH":"results",
                    "CRM_API_BODY_TEMPLATE":'{"filterGroups":[{"filters":[{"field":"email","value":"{{email}}"}]}]}'}
        with patch.dict(assistant.os.environ,settings,clear=True), patch("assistant.request_json",return_value={"results":[]}) as req:
            self.assertIsNone(assistant.CRM("api").lookup("contact@company.example"))
            self.assertEqual(req.call_args.kwargs["payload"]["filterGroups"][0]["filters"][0]["value"],"contact@company.example")
    def test_root_array_api_response(self):
        settings = {"CRM_API_URL":"https://crm.example/search","CRM_API_TOKEN":"dummy"}
        with patch.dict(assistant.os.environ,settings,clear=True), patch("assistant.request_json",return_value=[{"email":"contact@company.example","company":"Example"}]):
            self.assertEqual(assistant.CRM("api").lookup("contact@company.example").company,"Example")
    def test_product_context_stays_in_private_analysis(self):
        with patch.dict(assistant.os.environ,{"PRODUCT_NAME":"Fiction SaaS","PRODUCT_CONTEXT":"Custom workflow","REPORT_LANGUAGE":"pt-BR"},clear=True):
            ai=object.__new__(assistant.Intelligence)
            with patch.object(ai,"ask",return_value=("ok",[])) as call:
                ai.research("company.example","Public Company")
                self.assertNotIn("Custom workflow",call.call_args.args[1])
                ai.guidance("Public fact","note","Pro")
                self.assertIn("Custom workflow",call.call_args.args[1])
                self.assertIn("pt-BR",call.call_args.args[0])
    def test_custom_booking_keyword(self):
        self.assertIsNotNone(assistant.parse_booking(event(summary="Intro Kickoff"),organizer_email="manager@example.org",
                              internal_domains={"example.org"},now=NOW,keywords=("kickoff",)))
    def test_personal_organizer_not_treated_as_entire_domain(self):
        row=event(organizer={"email":"manager@gmail.com"},description="",attendees=[{"email":"manager@gmail.com"},{"email":"customer@gmail.com"}])
        result=assistant.parse_booking(row,organizer_email="manager@gmail.com",internal_domains=set(),now=NOW)
        self.assertEqual(result.customer_email,"customer@gmail.com")
    def test_portuguese_report(self):
        _,_,body=assistant.render(parse(event()),None,ZoneInfo("UTC"),"ICP provável",[],language="pt-BR")
        self.assertIn("motivação não identificada",body)

    def test_pipeline_dry_run_and_send(self):
        settings = {"REPORT_RECIPIENT":"manager@example.org","GOOGLE_ORGANIZER_EMAIL":"manager@example.org",
                    "TIMEZONE":"UTC","CRM_MODE":"none"}
        now = NOW + timedelta(hours=8)
        future = now + timedelta(hours=1)
        row = event(created=(now-timedelta(days=30)).isoformat(),start={"dateTime":future.isoformat()})
        with patch.dict(assistant.os.environ,settings,clear=True), \
             patch("assistant.Google") as google, patch("assistant.Intelligence") as ai:
            google.return_value.account.return_value = "manager@example.org"
            google.return_value.events.return_value = [row]
            google.return_value.was_sent.return_value = False
            ai.return_value.research.return_value = ("Public fact",["https://company.example"])
            ai.return_value.guidance.return_value = "A useful report"
            self.assertEqual(assistant.run(send=False,now=now),0)
            google.return_value.send.assert_not_called()
            self.assertEqual(assistant.run(send=True,now=now),0)
            google.return_value.send.assert_called_once()
            self.assertEqual(google.return_value.send.call_args.args[1],"manager@example.org")
            self.assertIn("AIO",google.return_value.send.call_args.args[-1])
    def test_pipeline_skips_duplicate(self):
        settings = {"REPORT_RECIPIENT":"manager@example.org","TIMEZONE":"UTC","CRM_MODE":"none"}
        now = NOW + timedelta(hours=8)
        row = event(created=(now-timedelta(days=30)).isoformat(),start={"dateTime":(now+timedelta(hours=1)).isoformat()})
        with patch.dict(assistant.os.environ,settings,clear=True), \
             patch("assistant.Google") as google, patch("assistant.Intelligence") as ai:
            google.return_value.account.return_value = "manager@example.org"
            google.return_value.events.return_value = [row]
            google.return_value.was_sent.return_value = True
            self.assertEqual(assistant.run(send=True,now=now),0)
            ai.assert_not_called()
            google.return_value.send.assert_not_called()
    def test_pipeline_blocks_non_self_recipient(self):
        with patch.dict(assistant.os.environ,{"REPORT_RECIPIENT":"other@example.org"},clear=True), patch("assistant.Google") as google:
            google.return_value.account.return_value = "manager@example.org"
            with self.assertRaises(assistant.ApiError):
                assistant.run(send=True,now=NOW)
            google.return_value.events.assert_not_called()

if __name__ == "__main__":
    unittest.main()
