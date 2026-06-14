import os
from datetime import datetime

try:
    from twilio.rest import Client
    TWILIO_OK = True
except ImportError:
    TWILIO_OK = False

class SMSNotifier:
    def __init__(self):
        self.sid   = os.getenv("TWILIO_ACCOUNT_SID", "")
        self.token = os.getenv("TWILIO_AUTH_TOKEN", "")
        self.from_ = os.getenv("TWILIO_PHONE_NUMBER", "")
        self._c    = None
        if TWILIO_OK and self.sid and self.token:
            self._c = Client(self.sid, self.token)
            print("[SMS] Twilio ready.")
        else:
            print("[SMS] Console fallback active.")

    def send(self, to, body):
        phone = to if to.startswith("+") else "+" + to
        if self._c:
            try:
                m = self._c.messages.create(body=body, from_=self.from_, to=phone)
                print("[SMS] Sent SID:" + m.sid)
                return True
            except Exception as e:
                print("[SMS] Error: " + str(e))
                return False
        print("\n" + "-"*50 + "\n[SMS] To:" + phone + "\n" + body + "\n" + "-"*50)
        return True

    def send_confirmation(self, to, name, appt_time, doctor):
        return self.send(to, "Hello " + name + "! Appointment with " + doctor + " confirmed for " + appt_time.strftime("%d %b %Y %I:%M %p") + ". Smart Hospital AI")

    def send_update(self, to, name, orig, new_t, delay, doctor):
        return self.send(to, "Hi " + name + ", your appointment with " + doctor + " moved from " + orig.strftime("%I:%M %p") + " to " + new_t.strftime("%I:%M %p") + " (+" + str(delay) + " min). Smart Hospital AI")

    def send_checkin(self, to, name, pos, wait):
        return self.send(to, "Hi " + name + ", checked in! Position #" + str(pos) + ", wait ~" + str(wait) + " min. Smart Hospital AI")

_n = None
def get_notifier():
    global _n
    if _n is None: _n = SMSNotifier()
    return _n

def notify_confirmation(to, name, t, doctor): return get_notifier().send_confirmation(to, name, t, doctor)
def notify_update(to, name, orig, new_t, delay, doctor): return get_notifier().send_update(to, name, orig, new_t, delay, doctor)
def notify_checkin(to, name, pos, wait): return get_notifier().send_checkin(to, name, pos, wait)
