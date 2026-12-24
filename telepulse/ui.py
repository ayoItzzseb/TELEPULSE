"""PySide6 desktop UI for TELEPULSE."""
from __future__ import annotations
import json
import threading
from datetime import datetime, timedelta, timezone

from PySide6.QtCore import Qt, QDateTime, QThread, Signal
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QListWidget, QListWidgetItem, QTextEdit, QLineEdit, QMessageBox,
    QInputDialog, QFormLayout, QProgressBar, QDateTimeEdit, QStackedWidget,
    QComboBox, QFrame, QSplitter, QCheckBox, QSizePolicy
)
from . import db
from .api import get_me, get_chat, TelegramAPIError, validate_message
from .security import get_token, set_token, delete_token, CredentialStoreError
from .sender import send_to_groups, schedule_status
from .validation import validate_chat_id, validate_group_title

class SendThread(QThread):
    progress = Signal(int, int, str)
    completed = Signal(dict)
    error = Signal(str)
    def __init__(self, token, groups, message):
        super().__init__()
        self.token, self.groups, self.message = token, groups, message
        self.cancel_event = threading.Event()
    def cancel(self):
        self.cancel_event.set()
    def run(self):
        try:
            result = send_to_groups(self.token, self.groups, self.message,
                lambda n, total, msg: self.progress.emit(n, total, msg), self.cancel_event)
            self.completed.emit(result)
        except Exception as exc:
            self.error.emit(str(exc))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("TELEPULSE | Message Control Center")
        self.setMinimumSize(900, 620)
        self.resize(1180, 780)
        self.thread: SendThread | None = None
        self.active_schedule_id: int | None = None
        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(14)
        self.sidebar = QFrame()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setFixedWidth(205)
        side = QVBoxLayout(self.sidebar)
        side.setContentsMargins(12, 18, 12, 14)
        brand = QLabel("TELEPULSE")
        brand.setObjectName("brand")
        side.addWidget(brand)
        subtitle = QLabel("MESSAGE CONTROL CENTER")
        subtitle.setObjectName("muted")
        side.addWidget(subtitle)
        side.addSpacing(24)
        self.stack = QStackedWidget()
        page_specs = [
            ("Dashboard", self.dashboard_page), ("Groups", self.groups_page),
            ("Templates", self.templates_page), ("Scheduler", self.scheduler_page),
            ("Activity", self.activity_page), ("Settings", self.settings_page),
        ]
        self.nav_buttons = []
        for index, (label, factory) in enumerate(page_specs):
            button = QPushButton(label)
            button.setObjectName("navSelected" if index == 0 else "nav")
            button.setCheckable(True)
            button.setChecked(index == 0)
            button.clicked.connect(lambda checked=False, i=index: self.navigate(i))
            self.nav_buttons.append(button)
            side.addWidget(button)
            self.stack.addWidget(factory())
        side.addStretch()
        self.connection = QLabel("● Not connected")
        self.connection.setObjectName("offline")
        self.connection.setWordWrap(True)
        side.addWidget(self.connection)
        layout.addWidget(self.sidebar)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)
        self.refresh_groups()
        self.refresh_templates()
        self.refresh_activity()
        self.refresh_schedules()
        self.timer = self.startTimer(15000)
        self.message.textChanged.connect(self.update_preview)
        self.update_preview()

    def navigate(self, index: int):
        self.stack.setCurrentIndex(index)
        for i, button in enumerate(self.nav_buttons):
            button.setObjectName("navSelected" if i == index else "nav")
            button.setChecked(i == index)
            button.style().unpolish(button)
            button.style().polish(button)

    def section_title(self, title: str, description: str):
        wrapper = QWidget()
        box = QVBoxLayout(wrapper)
        box.setContentsMargins(20, 16, 20, 16)
        heading = QLabel(title)
        heading.setObjectName("pageTitle")
        box.addWidget(heading)
        note = QLabel(description)
        note.setObjectName("muted")
        note.setWordWrap(True)
        box.addWidget(note)
        return wrapper, box

    def dashboard_page(self):
        page, layout = self.section_title("Dashboard", "Compose carefully, choose verified destinations, and review before delivery.")
        stats = QHBoxLayout()
        self.group_count = QLabel("0\nREADY GROUPS")
        self.schedule_count = QLabel("0\nUPCOMING")
        self.delivery_count = QLabel("0\nRECENT DELIVERIES")
        for card in (self.group_count, self.schedule_count, self.delivery_count):
            card.setObjectName("stat")
            card.setMinimumHeight(78)
            stats.addWidget(card)
        layout.addLayout(stats)
        layout.addWidget(QLabel("Message Studio"))
        self.message = QTextEdit()
        self.message.setPlaceholderText("Write your announcement. Plain text and links are supported.")
        self.message.setMinimumHeight(210)
        layout.addWidget(self.message, 1)
        self.char_count = QLabel("0 / 4096")
        self.char_count.setObjectName("muted")
        layout.addWidget(self.char_count)
        self.preview = QLabel("Your live preview will appear here.")
        self.preview.setObjectName("preview")
        self.preview.setWordWrap(True)
        self.preview.setMinimumHeight(56)
        layout.addWidget(self.preview)
        controls = QHBoxLayout()
        self.send_button = QPushButton("Send to verified groups")
        self.send_button.setObjectName("primary")
        self.send_button.clicked.connect(self.confirm_send)
        test = QPushButton("Send one-group test")
        test.setObjectName("orange")
        test.clicked.connect(self.send_test)
        save = QPushButton("Save as template")
        save.clicked.connect(self.save_template)
        self.cancel_button = QPushButton("Cancel pending sends")
        self.cancel_button.setEnabled(False)
        self.cancel_button.clicked.connect(self.cancel_send)
        for button in (self.send_button, test, save, self.cancel_button):
            controls.addWidget(button)
        layout.addLayout(controls)
        self.progress = QProgressBar()
        self.progress.setValue(0)
        layout.addWidget(self.progress)
        self.status = QLabel("Connect a bot in Settings, verify authorized groups, then enable destinations.")
        self.status.setObjectName("muted")
        layout.addWidget(self.status)
        return page

    def groups_page(self):
        page, layout = self.section_title("Approved groups", "Only manually registered, Telegram-recognized groups that you are authorized to post in can be selected.")
        self.group_list = QListWidget()
        self.group_list.itemChanged.connect(self.group_changed)
        layout.addWidget(self.group_list, 1)
        row = QHBoxLayout()
        for text, fn in [("Register group", self.add_group), ("Verify selected", self.verify_group), ("Remove", self.remove_group)]:
            button = QPushButton(text)
            button.clicked.connect(fn)
            row.addWidget(button)
        row.addStretch()
        layout.addLayout(row)
        return page

    def templates_page(self):
        page, layout = self.section_title("Message templates", "Templates are stored locally and can be reused or removed.")
        self.template_list = QListWidget()
        layout.addWidget(self.template_list, 1)
        row = QHBoxLayout()
        use = QPushButton("Load into Message Studio")
        use.clicked.connect(self.use_template)
        delete = QPushButton("Delete selected")
        delete.clicked.connect(self.delete_template)
        row.addWidget(use)
        row.addWidget(delete)
        layout.addLayout(row)
        return page

    def scheduler_page(self):
        page, layout = self.section_title("Scheduler", "Schedules use your computer's local time and require TELEPULSE to remain open. The app does not install a background service.")
        self.scheduled_message = QTextEdit()
        self.scheduled_message.setPlaceholderText("Scheduled announcement…")
        self.scheduled_message.setMaximumHeight(150)
        layout.addWidget(self.scheduled_message)
        self.when = QDateTimeEdit(QDateTime.currentDateTime().addSecs(600))
        self.when.setCalendarPopup(True)
        self.when.setDisplayFormat("yyyy-MM-dd HH:mm")
        layout.addWidget(self.when)
        row = QHBoxLayout()
        schedule = QPushButton("Schedule announcement")
        schedule.setObjectName("orange")
        schedule.clicked.connect(self.create_schedule)
        edit = QPushButton("Update selected schedule")
        edit.clicked.connect(self.edit_schedule)
        cancel = QPushButton("Cancel selected schedule")
        cancel.clicked.connect(self.cancel_schedule)
        row.addWidget(schedule)
        row.addWidget(edit)
        row.addWidget(cancel)
        row.addStretch()
        layout.addLayout(row)
        self.schedule_list = QListWidget()
        layout.addWidget(self.schedule_list, 1)
        return page

    def activity_page(self):
        page, layout = self.section_title("Delivery activity", "A local record of destinations, timestamps and outcomes. Secret credentials are never stored here.")
        row = QHBoxLayout()
        self.activity_filter = QComboBox()
        self.activity_filter.addItems(["All", "Sent", "Failed", "Cancelled", "Skipped"])
        self.activity_filter.currentTextChanged.connect(self.refresh_activity)
        row.addWidget(QLabel("Show:"))
        row.addWidget(self.activity_filter)
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh_activity)
        row.addWidget(refresh)
        row.addStretch()
        layout.addLayout(row)
        self.activity = QListWidget()
        layout.addWidget(self.activity, 1)
        return page

    def settings_page(self):
        page, layout = self.section_title("Settings", "Connect through the official Telegram Bot API using a BotFather token.")
        form = QFormLayout()
        self.token_field = QLineEdit()
        self.token_field.setEchoMode(QLineEdit.Password)
        self.token_field.setPlaceholderText("Paste token from @BotFather")
        form.addRow("Bot token", self.token_field)
        layout.addLayout(form)
        row = QHBoxLayout()
        save = QPushButton("Save securely")
        save.clicked.connect(self.save_token)
        test = QPushButton("Test connection")
        test.setObjectName("primary")
        test.clicked.connect(self.test_connection)
        remove = QPushButton("Forget token")
        remove.clicked.connect(self.forget_token)
        row.addWidget(save)
        row.addWidget(test)
        row.addWidget(remove)
        row.addStretch()
        layout.addLayout(row)
        guidance = QLabel("Token storage uses the OS credential store through keyring. On Windows this is the Windows Credential Manager. If a secure backend is unavailable, saving fails closed; TELEPULSE never writes the bot token into its database or logs.")
        guidance.setWordWrap(True)
        guidance.setObjectName("muted")
        layout.addWidget(guidance)
        layout.addStretch()
        return page

    def timerEvent(self, event):
        self.check_schedules()

    def token(self):
        try:
            return get_token()
        except CredentialStoreError as exc:
            QMessageBox.critical(self, "Credential store unavailable", str(exc))
            return None

    def save_token(self):
        token = self.token_field.text().strip()
        if not token:
            QMessageBox.warning(self, "Missing token", "Paste your BotFather token first.")
            return
        try:
            # Credential-store call only; token never enters app database or logger.
            set_token(token)
            self.token_field.clear()
            QMessageBox.information(self, "Saved", "Token stored in the operating system credential store.")
        except CredentialStoreError as exc:
            QMessageBox.critical(self, "Secure storage failed", str(exc))

    def forget_token(self):
        if QMessageBox.question(self, "Forget bot token", "Remove the saved token from the system credential store?") != QMessageBox.Yes:
            return
        try:
            delete_token()
            self.connection.setText("● Not connected")
            self.connection.setObjectName("offline")
            self.restyle(self.connection)
            QMessageBox.information(self, "Removed", "Saved token removed.")
        except CredentialStoreError as exc:
            QMessageBox.critical(self, "Could not remove token", str(exc))

    def test_connection(self):
        token = self.token_field.text().strip() or self.token()
        if not token:
            QMessageBox.warning(self, "Missing token", "Enter or save your bot token.")
            return
        try:
            bot = get_me(token)
            username = bot.get("username", "bot")
            self.connection.setText("● Connected as @" + username)
            self.connection.setObjectName("online")
            self.restyle(self.connection)
            QMessageBox.information(self, "Connected", f"Telegram verified this bot as @{username}.")
        except TelegramAPIError as exc:
            QMessageBox.critical(self, "Connection failed", str(exc))

    @staticmethod
    def restyle(widget):
        widget.style().unpolish(widget)
        widget.style().polish(widget)

    def add_group(self):
        chat_id, ok = QInputDialog.getText(self, "Register destination", "Telegram numeric group chat ID:")
        if not ok:
            return
        try:
            chat_id = validate_chat_id(chat_id)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid chat ID", str(exc))
            return
        title, ok = QInputDialog.getText(self, "Group label", "Friendly name for this destination:")
        if not ok:
            return
        try:
            title = validate_group_title(title)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid label", str(exc))
            return
        answer = QMessageBox.question(self, "Authorization required", "Do you own/administer this group or have explicit permission to post announcements there?\n\nRegistering does not verify Telegram membership or posting rights. Verify with Telegram next.")
        if answer == QMessageBox.Yes:
            db.put_group(chat_id, title, enabled=0, verified=False)
            self.refresh_groups()

    def verify_group(self):
        item = self.group_list.currentItem()
        if not item:
            return
        token = self.token()
        if not token:
            QMessageBox.warning(self, "Not connected", "Save a bot token first.")
            return
        chat_id = item.data(Qt.UserRole)
        try:
            chat = get_chat(token, chat_id)
            if chat.get("type") not in ("group", "supergroup"):
                raise ValueError("This chat is not a Telegram group or supergroup.")
            # getChat establishes Telegram destination identity, not admin permission.
            db.set_group_verification(chat_id, chat.get("title", item.text()), True)
            QMessageBox.information(self, "Telegram verified", "Telegram recognizes this group. The app cannot independently prove your posting authorization; your explicit permission confirmation remains required.")
            self.refresh_groups()
        except (TelegramAPIError, ValueError) as exc:
            QMessageBox.critical(self, "Verification failed", str(exc))

    def remove_group(self):
        item = self.group_list.currentItem()
        if item and QMessageBox.question(self, "Remove group", f"Remove {item.text()} from your local allowlist?") == QMessageBox.Yes:
            db.remove_group(item.data(Qt.UserRole))
            self.refresh_groups()

    def group_changed(self, item):
        is_enabled = item.checkState() == Qt.Checked
        if not db.enable_group(item.data(Qt.UserRole), is_enabled) and is_enabled:
            item.setCheckState(Qt.Unchecked)
            QMessageBox.warning(self, "Verify first", "This destination must be verified with Telegram before enabling it.")
        self.update_stats()

    def refresh_groups(self):
        if not hasattr(self, "group_list"):
            return
        self.group_list.blockSignals(True)
        self.group_list.clear()
        for group in db.get_groups():
            verified = bool(group["verified"])
            state = "VERIFIED" if verified else "UNVERIFIED — verify before enabling"
            item = QListWidgetItem(f"{group['title']}  ({group['chat_id']})\n{state}")
            item.setData(Qt.UserRole, group["chat_id"])
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if group["enabled"] and verified else Qt.Unchecked)
            if not verified:
                item.setForeground(Qt.gray)
            self.group_list.addItem(item)
        self.group_list.blockSignals(False)
        self.update_stats()

    def selected_groups(self):
        return [{"chat_id": g["chat_id"], "title": g["title"]} for g in db.get_enabled_groups()]

    def confirm_send(self):
        groups, message = self.selected_groups(), self.message.toPlainText()
        try:
            validate_message(message)
        except ValueError as exc:
            QMessageBox.warning(self, "Message not ready", str(exc))
            return
        if not groups:
            QMessageBox.warning(self, "No destinations", "Verify and enable at least one authorized group.")
            return
        names = "\n".join("• " + g["title"] for g in groups)
        answer = QMessageBox.question(self, "Confirm multi-send", f"Send this message to {len(groups)} verified, enabled destination(s)?\n\n{names}\n\nPreview:\n{message[:500]}")
        if answer == QMessageBox.Yes:
            self.start_send(groups, message)

    def send_test(self):
        groups = self.selected_groups()
        if not groups:
            QMessageBox.warning(self, "No destinations", "Verify and enable a group before testing.")
            return
        options = [f"{g['title']}  ({g['chat_id']})" for g in groups]
        choice, ok = QInputDialog.getItem(self, "Send one-group test", "Exactly one destination will receive this test:", options, 0, False)
        if not ok:
            return
        target = groups[options.index(choice)]
        original = self.message.toPlainText()
        try:
            validate_message(original)
            test_message = "[TELEPULSE TEST] " + original
            validate_message(test_message)
        except ValueError as exc:
            QMessageBox.warning(self, "Message not ready", str(exc))
            return
        if QMessageBox.question(self, "Confirm test send", f"Send a clearly marked test message to exactly one group?\n\n{target['title']} ({target['chat_id']})\n\n[Test message] {original[:350]}") == QMessageBox.Yes:
            self.start_send([target], test_message)

    def start_send(self, groups, message, schedule_id=None):
        token = self.token()
        if not token:
            QMessageBox.warning(self, "Not connected", "Save a bot token in Settings.")
            if schedule_id:
                db.set_schedule_status(schedule_id, "failed")
            return
        if self.thread and self.thread.isRunning():
            QMessageBox.warning(self, "Busy", "A send operation is already running.")
            if schedule_id:
                db.set_schedule_status(schedule_id, "pending")
            return
        self.active_schedule_id = schedule_id
        self.progress.setMaximum(len(groups))
        self.progress.setValue(0)
        self.cancel_button.setEnabled(True)
        self.send_button.setEnabled(False)
        self.thread = SendThread(token, groups, message)
        self.thread.progress.connect(self.on_progress)
        self.thread.completed.connect(self.on_done)
        self.thread.error.connect(self.on_send_error)
        self.thread.finished.connect(self.on_thread_finished)
        self.thread.start()

    def cancel_send(self):
        if self.thread and self.thread.isRunning():
            self.thread.cancel()
            self.status.setText("Cancellation requested; the in-flight Telegram request will finish first.")

    def on_progress(self, current, total, text):
        self.progress.setMaximum(total)
        self.progress.setValue(current)
        self.status.setText(text)

    def on_done(self, result):
        self.status.setText(f"Finished: {result['sent']} sent, {result['failed']} failed, {result['cancelled']} cancelled out of {result['total']}.")
        if self.active_schedule_id is not None:
            db.set_schedule_status(self.active_schedule_id, schedule_status(result))
            self.active_schedule_id = None
        self.refresh_activity()
        self.refresh_schedules()

    def on_send_error(self, error):
        self.status.setText("Delivery failed before completion. Review Activity and verify before retrying.")
        QMessageBox.critical(self, "Send error", error)
        if self.active_schedule_id is not None:
            db.set_schedule_status(self.active_schedule_id, "failed")
            self.active_schedule_id = None

    def on_thread_finished(self):
        self.cancel_button.setEnabled(False)
        self.send_button.setEnabled(True)
        self.refresh_activity()

    def update_preview(self):
        text = self.message.toPlainText()
        if hasattr(self, "char_count"):
            self.char_count.setText(f"{len(text)} / 4096 characters")
            self.char_count.setObjectName("danger" if len(text) > 4096 else "muted")
            self.restyle(self.char_count)
        if hasattr(self, "preview"):
            self.preview.setText(text[:800] if text else "Your live preview will appear here.")

    def save_template(self):
        body = self.message.toPlainText()
        try:
            validate_message(body)
        except ValueError as exc:
            QMessageBox.warning(self, "Template not saved", str(exc))
            return
        name, ok = QInputDialog.getText(self, "Save template", "Template name:")
        if ok:
            name = name.strip()
            if not name or len(name) > 100:
                QMessageBox.warning(self, "Invalid name", "Template name must contain 1–100 characters.")
                return
            exists = any(row["name"].casefold() == name.casefold() for row in db.get_templates())
            if exists and QMessageBox.question(self, "Replace template?", f"A template named '{name}' already exists. Replace it?") != QMessageBox.Yes:
                return
            db.save_template(name, body)
            self.refresh_templates()

    def refresh_templates(self):
        if not hasattr(self, "template_list"):
            return
        self.template_list.clear()
        for template in db.get_templates():
            item = QListWidgetItem(template["name"])
            item.setData(Qt.UserRole, template["body"])
            item.setData(Qt.UserRole + 1, template["id"])
            self.template_list.addItem(item)

    def use_template(self):
        item = self.template_list.currentItem()
        if item:
            self.message.setPlainText(item.data(Qt.UserRole))
            self.navigate(0)

    def delete_template(self):
        item = self.template_list.currentItem()
        if item and QMessageBox.question(self, "Delete template", f"Delete '{item.text()}'?") == QMessageBox.Yes:
            db.delete_template(item.data(Qt.UserRole + 1))
            self.refresh_templates()

    def selected_schedule_id(self):
        item = self.schedule_list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def create_schedule(self):
        groups, body = self.selected_groups(), self.scheduled_message.toPlainText()
        try:
            validate_message(body)
        except ValueError as exc:
            QMessageBox.warning(self, "Schedule not created", str(exc))
            return
        if not groups:
            QMessageBox.warning(self, "No destinations", "Enable at least one verified destination.")
            return
        local_dt = self.when.dateTime().toPython()
        if local_dt <= datetime.now():
            QMessageBox.warning(self, "Invalid time", "Choose a future date and time.")
            return
        local_aware = local_dt.astimezone()
        utc_iso = local_aware.astimezone(timezone.utc).isoformat(timespec="seconds")
        label = local_aware.strftime("%Y-%m-%d %H:%M %Z")
        if QMessageBox.question(self, "Confirm schedule", f"Schedule this message for {len(groups)} verified group(s) at {label} local time?") == QMessageBox.Yes:
            db.add_schedule(body, [g["chat_id"] for g in groups], utc_iso)
            self.scheduled_message.clear()
            self.refresh_schedules()

    def refresh_schedules(self):
        if not hasattr(self, "schedule_list"):
            return
        self.schedule_list.clear()
        for item in db.get_schedules("pending"):
            try:
                local = datetime.fromisoformat(item["send_at"]).astimezone()
                when = local.strftime("%Y-%m-%d %H:%M %Z")
                ids = json.loads(item["chat_ids"])
            except (ValueError, TypeError):
                when, ids = item["send_at"], []
            row = QListWidgetItem(f"#{item['id']}  {when}  |  {len(ids)} group(s)  |  {item['body'][:90]}")
            row.setData(Qt.UserRole, item["id"])
            row.setData(Qt.UserRole + 1, item["body"])
            row.setData(Qt.UserRole + 2, item["chat_ids"])
            row.setData(Qt.UserRole + 3, item["send_at"])
            self.schedule_list.addItem(row)
        self.update_stats()

    def edit_schedule(self):
        item = self.schedule_list.currentItem()
        if not item:
            return
        self.scheduled_message.setPlainText(item.data(Qt.UserRole + 1))
        try:
            scheduled = datetime.fromisoformat(item.data(Qt.UserRole + 3))
        except (ValueError, TypeError):
            scheduled = datetime.now(timezone.utc) + timedelta(minutes=10)
        self.when.setDateTime(QDateTime.fromPython(scheduled.astimezone()))
        if QMessageBox.question(self, "Update schedule", "Replace this pending schedule with the current message and time?") == QMessageBox.Yes:
            from .scheduling import decode_chat_ids
            ids = decode_chat_ids(item.data(Qt.UserRole + 2))
            self.update_schedule_record(item.data(Qt.UserRole), self.scheduled_message.toPlainText(), ids,
                self.when.dateTime().toPython().astimezone().astimezone(timezone.utc).isoformat(timespec="seconds"))
            self.refresh_schedules()

    def update_schedule_record(self, schedule_id, body, chat_ids, send_at):
        from .db import update_schedule
        try:
            validate_message(body)
            if datetime.fromisoformat(send_at) <= datetime.now(timezone.utc):
                raise ValueError("Choose a future date and time.")
            update_schedule(schedule_id, body, chat_ids, send_at)
        except (ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Schedule not updated", str(exc))

    def cancel_schedule(self):
        schedule_id = self.selected_schedule_id()
        if schedule_id and QMessageBox.question(self, "Cancel schedule", "Cancel this pending announcement?") == QMessageBox.Yes:
            if not db.cancel_schedule(schedule_id):
                QMessageBox.warning(self, "Too late", "This schedule is no longer pending.")
            self.refresh_schedules()

    def check_schedules(self):
        if self.thread and self.thread.isRunning():
            return
        now_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")
        for item in db.claim_due_schedules(now_iso):
            try:
                from .scheduling import decode_chat_ids
                target_ids = set(decode_chat_ids(item["chat_ids"]))
            except (ValueError, TypeError):
                db.set_schedule_status(item["id"], "invalid")
                continue
            groups = [g for g in self.selected_groups() if g["chat_id"] in target_ids]
            if not groups:
                db.set_schedule_status(item["id"], "skipped")
                db.log("Scheduled announcement", "Skipped", "No scheduled destinations remain verified and enabled.")
                continue
            self.start_send(groups, item["body"], schedule_id=item["id"])
            break
        self.refresh_schedules()

    def refresh_activity(self, *_):
        if not hasattr(self, "activity"):
            return
        status = self.activity_filter.currentText() if hasattr(self, "activity_filter") else "All"
        self.activity.clear()
        rows = db.get_logs(None if status == "All" else status)
        if not rows:
            self.activity.addItem("No delivery activity yet.")
        for row in rows:
            self.activity.addItem(f"{row['created_at']}  |  {row['status']}  |  {row['group_title']}  |  {row['detail']}")
        if hasattr(self, "delivery_count"):
            self.delivery_count.setText(f"{len(rows)}\nRECENT DELIVERIES")

    def update_stats(self):
        if hasattr(self, "group_count"):
            self.group_count.setText(f"{len(self.selected_groups())}\nREADY GROUPS")
            self.schedule_count.setText(f"{len(db.get_schedules('pending'))}\nUPCOMING")

    def closeEvent(self, event):
        if self.thread and self.thread.isRunning():
            self.thread.cancel()
            self.thread.wait(25000)
        event.accept()
