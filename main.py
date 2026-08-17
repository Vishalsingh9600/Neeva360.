"""
main.py
Neeva360 — Smart Life Assistant
Entry point: initialises the local database, builds the screen
manager, and runs a background thread that watches connectivity so
the app auto-syncs the moment it comes back online (in addition to
the manual "Sync now" button on Home).
"""

import threading
import time

from kivy.app import App
from kivy.lang import Builder
from kivy.uix.screenmanager import ScreenManager
from kivy.clock import Clock
from kivy.properties import BooleanProperty, NumericProperty

from services import database as db
from services import sync_service
from services import location_service

from screens.home_screen import HomeScreen
from screens.money_screen import MoneyScreen
from screens.study_screen import StudyScreen
from screens.mental_health_screen import MentalHealthScreen
from screens.jobs_screen import JobsScreen
from screens.health_screen import HealthScreen
from screens.housing_screen import HousingScreen
from screens.backup_screen import BackupScreen
from screens.labour_screen import LabourScreen
from screens.property_screen import PropertyScreen
from screens.doubt_screen import DoubtScreen
from screens.counselling_screen import CounsellingScreen
from screens.notifications_screen import NotificationsScreen
from screens.profile_screen import ProfileScreen

CONNECTIVITY_POLL_SECONDS = 15


class Neeva360ScreenManager(ScreenManager):
    """Thin subclass so every screen can reach the running App via
    `self.manager.app_ref` without importing kivy.app.App.get_running_app()
    all over the place."""
    app_ref = None


class Neeva360App(App):
    is_online = BooleanProperty(False)
    user_id = NumericProperty(0)

    def build(self):
        db.init_db()
        self.user_id = db.get_or_create_local_user(name="Guest")

        self.title = "Neeva360 — Smart Life Assistant"
        Builder.load_file("neeva360.kv")

        sm = Neeva360ScreenManager()
        sm.app_ref = self

        sm.add_widget(HomeScreen(name="home"))
        sm.add_widget(ProfileScreen(name="profile"))
        sm.add_widget(MoneyScreen(name="money"))
        sm.add_widget(StudyScreen(name="study"))
        sm.add_widget(MentalHealthScreen(name="mental_health"))
        sm.add_widget(JobsScreen(name="jobs"))
        sm.add_widget(HealthScreen(name="health"))
        sm.add_widget(HousingScreen(name="housing"))
        sm.add_widget(BackupScreen(name="backup"))
        sm.add_widget(LabourScreen(name="labour"))
        sm.add_widget(PropertyScreen(name="property"))
        sm.add_widget(DoubtScreen(name="doubt"))
        sm.add_widget(CounsellingScreen(name="counselling"))
        sm.add_widget(NotificationsScreen(name="notifications"))

        self.sm = sm
        return sm

    def on_start(self):
        location_service.start_gps()
        self._was_online = False
        threading.Thread(target=self._connectivity_loop, daemon=True).start()

    def on_stop(self):
        location_service.stop_gps()

    # ---------------------------------------------------- background loop --

    def _connectivity_loop(self):
        """Runs for the life of the app. Polls connectivity; the instant
        we transition from offline -> online, kicks off a full sync
        (push queued writes, pull fresh listings) without the user
        having to do anything."""
        while True:
            online = sync_service.is_online()
            Clock.schedule_once(lambda dt, o=online: setattr(self, "is_online", o))

            if online and not self._was_online:
                loc = location_service.get_current_location(self.user_id, wait_seconds=2.0)
                sync_service.full_sync(loc.get("lat"), loc.get("lng"))
                Clock.schedule_once(lambda dt: self._refresh_current_screen())

            self._was_online = online
            time.sleep(CONNECTIVITY_POLL_SECONDS)

    def _refresh_current_screen(self):
        current = self.sm.current_screen
        if hasattr(current, "refresh"):
            current.refresh()


if __name__ == "__main__":
    Neeva360App().run()
