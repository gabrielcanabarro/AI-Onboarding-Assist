import base64
from datetime import datetime, timedelta, timezone
from email import message_from_bytes
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from zoneinfo import ZoneInfo

import assistant
from test_assistant import event

NOW = datetime(2027, 1, 5, 11, tzinfo=timezone.utc)  # 08:00 in Brazil
TZ = ZoneInfo("America/Sao_Paulo")
SETTINGS = {"REPORT_RECIPIENT": "manager@example.org", "TLDV_API_KEY": "test-key",
            "REPORT_LANGUAGE": "pt-BR", "CRM_MODE": "none", "TLDV_LOOKBACK_DAYS": "180"}

def today_event(**updates):
    row = event(created="2026-10-01T00:00:00Z",
                start={"dateTime": (NOW + timedelta(hours=2)).isoformat()})
    row.update(updates)
    return row

def parse(row):
    return assistant.parse_booking(row, organizer_email="manager@example.org",
        internal_domains={"example.org"}, now=NOW, window=assistant.day_window(NOW, TZ))

def previous(day, id="prior", email="contact@company.example", **updates):
    row = {"id": id, "name": "Customer kickoff",
           "happenedAt": (NOW-timedelta(days=day)).isoformat(),
           "url": "https://tldv.io/app/meetings/" + id,
           "organizer": {"email": "manager@example.org"},
           "invitees": [{"email": email}], "duration": 1800}
    row.update(updates)
    return row

def booking():
    return parse(today_event(summary="Follow-up — Example", description=
        "Invitee: Example Contact (contact@company.example)\nAccount email: billing@company.example"))

class DailyAndFollowupTests(TestCase):
    def test_day_window_local_midnight_and_dst(self):
        start, end = assistant.day_window(NOW, TZ)
        self.assertEqual(start.isoformat(), "2027-01-05T00:00:00-03:00")
        self.assertEqual(end.isoformat(), "2027-01-06T00:00:00-03:00")
        start, end = assistant.day_window(datetime(2027,3,14,15,tzinfo=timezone.utc), ZoneInfo("America/New_York"))
        self.assertEqual((end.astimezone(timezone.utc)-start.astimezone(timezone.utc)).total_seconds(), 23*3600)
    def test_local_day_includes_old_bookings_and_excludes_next_midnight(self):
        self.assertIsNotNone(parse(today_event()))
        start,end = assistant.day_window(NOW,TZ)
        self.assertIsNotNone(parse(today_event(start={"dateTime": start.isoformat()})))
        self.assertIsNone(parse(today_event(start={"dateTime": end.isoformat()})))
        self.assertIsNone(parse(today_event(start={"dateTime": (start-timedelta(seconds=1)).isoformat()})))
        row=today_event(); del row["created"]
        self.assertIsNotNone(parse(row))
    def test_followup_classification_and_distinct_identities(self):
        b=booking()
        self.assertEqual(b.kind,"followup")
        self.assertEqual(b.customer_email,"billing@company.example")
        self.assertEqual(b.participant_emails, ("billing@company.example","contact@company.example"))
        self.assertEqual(parse(today_event(summary="Onboarding follow up")).kind,"followup")
        self.assertEqual(parse(today_event(summary="Customer call",description="Event type: Follow-up")).kind,"followup")
        self.assertEqual(parse(today_event(description="Invitee: Client (contact@company.example)\nSchedule a follow-up after the call.")).kind,"onboarding")
        self.assertEqual(parse(today_event(summary="Followup recurring",recurringEventId="series")).kind,"followup")
    def test_followup_excludes_group_and_other_organizer_without_attendance(self):
        self.assertIsNone(parse(today_event(summary="Group Follow-up")))
        row=today_event(summary="Follow-up",organizer={"email":"contact@company.example"},attendees=[])
        self.assertIsNone(parse(row))
        row["attendees"]=[{"email":"manager@example.org","responseStatus":"accepted"}]
        self.assertEqual(parse(row).kind,"followup")
        row["attendees"][0]["responseStatus"]="declined"
        self.assertIsNone(parse(row))
    def test_gcal_pages_without_keyword_or_creation_filter(self):
        google=object.__new__(assistant.Google); google.token="test"
        with patch("assistant.request_json",side_effect=[{"items":[today_event()],"nextPageToken":"next"},
              {"items":[today_event(id="b",summary="Follow-up")]}]) as req:
            self.assertEqual(len(google.events(*assistant.day_window(NOW,TZ))),2)
            params=parse_qs(urlsplit(req.call_args_list[0].args[1]).query)
            self.assertEqual(params["timeMin"],["2027-01-05T00:00:00-03:00"])
            self.assertEqual(params["timeMax"],["2027-01-06T00:00:00-03:00"])
            self.assertNotIn("q",params)
            self.assertNotIn("updatedMin",params)
            self.assertEqual(parse_qs(urlsplit(req.call_args.args[1]).query)["pageToken"],["next"])
    def test_tldv_pages_and_latest_exact_identity_not_domain(self):
        with patch.dict(assistant.os.environ,SETTINGS,clear=True), patch("assistant.request_json",side_effect=[
                {"pages":2,"results":[previous(10,"older"),previous(2,"wrong","other@company.example")]},
                {"pages":2,"results":[previous(4,"latest","BILLING@COMPANY.EXAMPLE"),previous(-1,"future"),previous(1,"group",name="Group webinar")]},
                {"meetingId":"latest","data":[{"speaker":"Client","text":"We need a pilot list."},{"speaker":"Manager","text":"Confirm DNS next week."}]}]) as req:
            result=assistant.TLDVClient().evidence(booking(),NOW)
            self.assertEqual(result.meeting.id,"latest")
            self.assertEqual(result.source,"transcript")
            self.assertIn("Confirm DNS next week.",result.content)
            params=parse_qs(urlsplit(req.call_args_list[0].args[1]).query)
            self.assertEqual(params["onlyParticipated"],["true"])
            self.assertEqual(req.call_args_list[0].kwargs["extra_headers"]["x-api-key"],"test-key")
            self.assertIn("/latest/transcript",req.call_args.args[1])
    def test_tldv_expands_history_and_uses_same_meeting_notes(self):
        with patch.dict(assistant.os.environ,SETTINGS,clear=True), patch("assistant.request_json",side_effect=[
                {"pages":1,"results":[]},{"pages":1,"results":[previous(100,"prior")]},
                assistant.ApiError("missing",404),{"markdownContent":"Customer will confirm the list."}]) as req:
            result=assistant.TLDVClient().evidence(booking(),NOW)
            self.assertEqual(result.source,"notes")
            self.assertIn("confirm the list",result.content)
            self.assertIn("/prior/transcript",req.call_args_list[2].args[1])
            self.assertIn("/prior/notes",req.call_args_list[3].args[1])
    def test_tldv_inaccessible_latest_does_not_use_older_meeting(self):
        with patch.dict(assistant.os.environ,SETTINGS,clear=True), patch("assistant.request_json",side_effect=[
                {"pages":1,"results":[previous(5,"old"),previous(1,"latest")]},
                {"meetingId":"latest","data":[]}, {"markdownContent":""}]) as req:
            result=assistant.TLDVClient().evidence(booking(),NOW)
            self.assertEqual(result.meeting.id,"latest")
            self.assertEqual(result.source,"unavailable")
            self.assertEqual(req.call_count,3)
            body=assistant.render_followup(booking(),result,TZ,"",180,"pt-BR")[2]
            self.assertIn("pendências",body)
            self.assertIn("indisponíveis",body)
    def test_tldv_no_match_no_transcript_call(self):
        with patch.dict(assistant.os.environ,{**SETTINGS,"TLDV_LOOKBACK_DAYS":"90"},clear=True), patch("assistant.request_json",return_value={
            "pages":1,"results":[previous(1,"wrong","different@company.example")]}) as req:
            result=assistant.TLDVClient().evidence(booking(),NOW)
            self.assertIsNone(result.meeting)
            self.assertEqual(req.call_count,1)
            body=assistant.render_followup(booking(),result,TZ,"",90,"pt-BR")[2]
            self.assertIn("últimos 90 dias",body)
    def test_other_company_consultant_does_not_match_on_own(self):
        b=parse(today_event(summary="Follow-up",description=
            "Invitee: Consultant (consultant@agency.example)\nAccount email: billing@company.example"))
        with patch.dict(assistant.os.environ,{**SETTINGS,"TLDV_LOOKBACK_DAYS":"90"},clear=True), patch("assistant.request_json",return_value={
            "pages":1,"results":[previous(1,"consultant","consultant@agency.example"),previous(3,"actual","billing@company.example")]}) as req:
            match=assistant.TLDVClient().latest(b,NOW)
            self.assertEqual(match.id,"actual")
    def test_tldv_auth_failure_is_not_no_recording(self):
        with patch.dict(assistant.os.environ,SETTINGS,clear=True), patch("assistant.request_json",side_effect=assistant.ApiError("error",401)):
            with self.assertRaises(assistant.ApiError):
                assistant.TLDVClient().evidence(booking(),NOW)
    def test_tldv_mismatched_transcript_identity_fails_closed(self):
        with patch.dict(assistant.os.environ,SETTINGS,clear=True), patch("assistant.request_json",side_effect=[
                {"pages":1,"results":[previous(2)]},{"meetingId":"other","data":[{"text":"wrong"}]}]):
            with self.assertRaises(assistant.ApiError):
                assistant.TLDVClient().evidence(booking(),NOW)
    def test_followup_private_prompt_and_portuguese_render(self):
        p=assistant.PriorMeeting("prior","Last call",NOW-timedelta(days=1),"https://tldv.io/app/meetings/prior")
        ev=assistant.MeetingEvidence(p,"notes","Private meeting context")
        ai=object.__new__(assistant.Intelligence)
        with patch.dict(assistant.os.environ,SETTINGS,clear=True), patch.object(ai,"ask",return_value=("Pending items",[])) as call:
            self.assertEqual(ai.followup_summary(ev),"Pending items")
            self.assertIn("pt-BR",call.call_args.args[0])
            self.assertIn("Private meeting context",call.call_args.args[1])
            self.assertFalse(call.call_args.kwargs.get("web",False))
            body=assistant.render_followup(booking(),ev,TZ,"Pendências",180,"pt-BR")[2]
            self.assertIn("notas do tl;dv",body)
            self.assertIn("https://tldv.io/app/meetings/prior",body)
    def test_mixed_day_routes_independently_and_ignores_future_days(self):
        rows=[today_event(id="onboarding"),today_event(id="followup",summary="Follow-up"),
              today_event(id="tomorrow",summary="Follow-up",start={"dateTime":(NOW+timedelta(days=1)).isoformat()})]
        ev=assistant.MeetingEvidence(assistant.PriorMeeting("prior","Kickoff",NOW-timedelta(days=2),""),"transcript","Customer needs DNS.")
        with patch.dict(assistant.os.environ,SETTINGS,clear=True), patch("assistant.Google") as google, patch("assistant.TLDVClient") as tldv, patch("assistant.Intelligence") as ai:
            google.return_value.account.return_value="manager@example.org"
            google.return_value.events.return_value=rows
            google.return_value.was_sent.return_value=False
            tldv.return_value.evidence.return_value=ev
            tldv.return_value.lookback_days=180
            ai.return_value.research.return_value=("Public research",[])
            ai.return_value.guidance.return_value="Onboarding report"
            ai.return_value.followup_summary.return_value="Follow-up report"
            self.assertEqual(assistant.run(send=True,now=NOW),0)
            google.return_value.events.assert_called_once_with(*assistant.day_window(NOW,TZ))
            ai.return_value.research.assert_called_once()
            ai.return_value.followup_summary.assert_called_once_with(ev)
            self.assertEqual(google.return_value.send.call_count,2)
            self.assertEqual({c.args[0].kind for c in google.return_value.send.call_args_list},{"onboarding","followup"})
    def test_followup_without_recording_still_sends_clear_report_without_ai(self):
        with patch.dict(assistant.os.environ,SETTINGS,clear=True), patch("assistant.Google") as google, patch("assistant.TLDVClient") as tldv, patch("assistant.Intelligence") as ai:
            google.return_value.account.return_value="manager@example.org"
            google.return_value.events.return_value=[today_event(summary="Follow-up")]
            google.return_value.was_sent.return_value=False
            tldv.return_value.evidence.return_value=assistant.MeetingEvidence(None)
            tldv.return_value.lookback_days=180
            self.assertEqual(assistant.run(send=True,now=NOW),0)
            ai.assert_not_called()
            self.assertIn("Nenhuma reunião anterior",google.return_value.send.call_args.args[-1])
    def test_followup_failure_not_blocking_onboarding(self):
        rows=[today_event(id="fail",summary="Follow-up"),today_event(id="onboarding")]
        with patch.dict(assistant.os.environ,SETTINGS,clear=True), patch("assistant.Google") as google, patch("assistant.TLDVClient") as tldv, patch("assistant.Intelligence") as ai:
            google.return_value.account.return_value="manager@example.org"
            google.return_value.events.return_value=rows
            google.return_value.was_sent.return_value=False
            tldv.return_value.evidence.side_effect=assistant.ApiError("provider unavailable",503)
            ai.return_value.research.return_value=("Public research",[])
            ai.return_value.guidance.return_value="Onboarding report"
            self.assertEqual(assistant.run(send=True,now=NOW),1)
            google.return_value.send.assert_called_once()
            self.assertEqual(google.return_value.send.call_args.args[0].kind,"onboarding")
    def test_empty_day_does_not_require_tldv_or_ai(self):
        with patch.dict(assistant.os.environ,SETTINGS,clear=True), patch("assistant.Google") as google, patch("assistant.TLDVClient") as tldv, patch("assistant.Intelligence") as ai:
            google.return_value.account.return_value="manager@example.org"
            google.return_value.events.return_value=[]
            self.assertEqual(assistant.run(send=True,now=NOW),0)
            ai.assert_not_called()
            tldv.assert_not_called()
            google.return_value.send.assert_not_called()
    def test_followup_subject_keeps_dedup_marker_and_own_recipient(self):
        google=object.__new__(assistant.Google); google.token="test"
        b=booking()
        with patch("assistant.request_json") as req:
            google.send(b,"manager@example.org","Example","05/01/2027","Brief")
            msg=message_from_bytes(base64.urlsafe_b64decode(req.call_args.kwargs["payload"]["raw"]))
            self.assertEqual(msg["To"],"manager@example.org")
            from email.header import decode_header, make_header
            subject=str(make_header(decode_header(msg["Subject"])))
            self.assertIn("Follow-up",subject)
            self.assertIn(b.marker,subject)
