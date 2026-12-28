import json
from datetime import datetime
from PySide6.QtWidgets import QComboBox
import sys
import threading
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from PySide6.QtCore import QSettings, QThread, Signal, QTimer, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QPushButton, QMenu,
    QSystemTrayIcon, QVBoxLayout, QHBoxLayout, QGridLayout, QInputDialog, QMessageBox)
import network as net


class Check(QThread):
    result = Signal(int, str, object, int)

    def __init__(self, targets):
        super().__init__()
        self.targets = targets
        self.stop = threading.Event()

    def run(self):
        def task(index, ip):
            if not index:
                ip = net.gateway(self.stop)
            def progress(count, data):
                self.result.emit(index, ip, data, count)
            if not ip or net.probe(ip, self.stop, progress) is None:
                self.result.emit(index, ip or '—', None, 0)

        with ThreadPoolExecutor(max_workers=17) as pool:
            list(pool.map(task, range(len(self.targets)+1), [None]+self.targets))


class Panel(QWidget):
    def __init__(self, smoke=False):
        super().__init__()
        self.smoke = smoke
        self.job = None
        self.settings = QSettings('PingTest','PingTest')
        try:
            self.targets = net.DEFAULT if smoke else net.addresses(self.settings.value('targets',''))
        except ValueError:
            self.targets = net.DEFAULT
        self.setWindowTitle('Ping Test')
        self.setFixedWidth(490)
        self.setStyleSheet("""
            QWidget {background:#fffaf2;color:#392e27;font-size:14px}
            QPushButton {border:none;background:#f4e7d8;border-radius:12px;padding:10px 16px}
            QPushButton:hover {background:#eed7bf}
            QPushButton#main {background:#be4824;color:white;font-weight:600;padding:14px}
            QPushButton#main:hover {background:#a53e20}
            QComboBox {background:#faeddd;border-radius:12px;padding:12px}
            QMenu::item:selected {background:#faeddd}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(22,18,22,18)
        root.setSpacing(12)
        top = QHBoxLayout()
        title = QLabel('Ping Test')
        title.setStyleSheet('font-size:25px;font-weight:bold')
        top.addWidget(title,1)
        self.edit = QPushButton('Адреса')
        self.edit.clicked.connect(self.configure)
        top.addWidget(self.edit)
        root.addLayout(top)
        try:
            self.history = [] if smoke else json.loads(self.settings.value('history','[]'))
        except ValueError:
            self.history = []
        self.selector = QComboBox()
        self.selector.addItem('Текущий замер')
        for record in self.history:
            self.selector.addItem(record['date'])
        self.selector.currentIndexChanged.connect(self.recall)
        root.addWidget(self.selector)
        self.grid = QGridLayout()
        self.grid.setVerticalSpacing(7)
        root.addLayout(self.grid)
        self.button = QPushButton('Проверить сеть')
        self.button.setObjectName('main')
        self.button.clicked.connect(self.toggle)
        root.addWidget(self.button)
        self.reset()
        icon = QIcon(str(Path(__file__).parent/'branding/PingTest.png'))
        self.setWindowIcon(icon)
        self.tray = QSystemTrayIcon(icon,self)
        self.menu = QMenu(self)
        self.menu.addAction('Открыть Ping Test',self.open_panel)
        self.menu.addAction('Выход',QApplication.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.setToolTip('Ping Test')
        self.tray.activated.connect(lambda why: self.open_panel() if why == QSystemTrayIcon.Trigger else None)
        self.tray.show()
        QApplication.instance().aboutToQuit.connect(self.shutdown)

    def open_panel(self):
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, event):
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.hide()
            event.ignore()
        else:
            QApplication.quit()

    def shutdown(self):
        if self.job:
            self.job.stop.set()
            self.job.wait()
        self.tray.hide()

    def configure(self):
        raw, ok = QInputDialog.getMultiLineText(self,'Адреса','От 1 до 16 IPv4. Очистите для сброса.', '\n'.join(self.targets))
        if ok:
            try:
                self.targets = net.addresses(raw) if raw.strip() else net.DEFAULT
            except ValueError:
                QMessageBox.warning(self,'Адреса','Проверьте IPv4 и количество адресов.')
                return
            self.settings.setValue('targets',' '.join(self.targets))
            self.selector.setCurrentIndex(0)
            self.reset()

    def recall(self, index):
        if not index:
            self.reset()
            if hasattr(self, 'latest') and self.latest['targets'] == self.targets:
                self.render(self.latest)
        else:
            record = self.history[index-1]
            self.reset(record['targets'])
            self.render(record)

    def render(self, record):
        for i, data in enumerate(record['values']):
            self.update_row(i, record['gateway'] if not i else '', data, 4)

    def reset(self, targets=None):
        while self.grid.count():
            self.grid.takeAt(0).widget().deleteLater()
        self.rows = []
        for i, ip in enumerate(['Адрес','Шлюз'] + (targets or self.targets)):
            row = []
            for j, value in enumerate([ip]+(['Среднее','Потери','Ответы'] if not i else ['—']*3)):
                label = QLabel(value)
                if not i:
                    label.setStyleSheet('color:#786558;font-size:12px')
                row.append(label)
                self.grid.addWidget(label,i,j)
            if i:
                self.rows.append(row)
        QTimer.singleShot(0,self.adjustSize)

    def toggle(self):
        if self.job:
            self.job.stop.set()
            self.button.setEnabled(False)
            return
        self.reset()
        self.values = [None]*len(self.rows)
        self.selector.blockSignals(True)
        self.selector.setCurrentIndex(0)
        self.selector.blockSignals(False)
        self.selector.setEnabled(False)
        self.gateway = '—'
        self.edit.setEnabled(False)
        self.button.setText('Отменить')
        self.job = Check(self.targets)
        self.job.result.connect(self.update_row)
        self.job.finished.connect(self.done)
        self.job.start()

    def update_row(self, index, ip, data, count):
        if self.job and self.job.stop.is_set():
            return
        if self.job:
            self.values[index] = data
        name, avg, loss, state = self.rows[index]
        if index == 0:
            self.gateway = ip
            name.setText('Шлюз · '+ip)
        state.setText('—' if data is None else f'{len(data)} / {count}')
        loss.setText('—' if data is None else f'{100*(count-len(data))/count:.0f} %')
        avg.setText('—')
        if data:
            ms = sum(data)/len(data)
            avg.setText('<1 мс' if ms < 1 else f'{ms:.1f} мс')
        state.setStyleSheet('color:#217052' if data and len(data)==count else 'color:#a44925')

    def done(self):
        if not self.job.stop.is_set():
            self.latest = dict(date=datetime.now().strftime('%d.%m.%Y   %H:%M:%S'),
                               targets=self.targets, values=self.values, gateway=self.gateway)
            self.history.insert(0,self.latest)
            self.selector.insertItem(1,self.latest['date'])
            if len(self.history)>30:
                self.history.pop()
                self.selector.removeItem(31)
            if not self.smoke:
                self.settings.setValue('history', json.dumps(self.history))
        else:
            self.recall(0)
        self.selector.setEnabled(True)
        self.job.deleteLater()
        self.job = None
        self.edit.setEnabled(True)
        self.button.setEnabled(True)
        self.button.setText('Проверить снова')
        self.adjustSize()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    smoke = '--smoke-test' in sys.argv
    panel = Panel(smoke)
    panel.show()
    if smoke:
        def verify():
            passed = (not panel.tray.icon().isNull() and panel.job is None and
                      all(v and len(v)==4 for v in panel.values))
            app.exit(0 if passed else 1)
        def start():
            net.gateway = lambda stop: '127.0.0.1'
            panel.targets = ['127.0.0.1']
            panel.button.click()
            panel.job.finished.connect(lambda: QTimer.singleShot(100,verify))
        QTimer.singleShot(0,start)
        QTimer.singleShot(20000,lambda: app.exit(2))
    sys.exit(app.exec())
