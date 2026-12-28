import os
os.environ['QT_QPA_PLATFORM']='offscreen'
import unittest
from unittest.mock import patch
import time
import threading
import sys
import desktop
import network as net


class TestPing(unittest.TestCase):
    def test_addresses(self):
        self.assertEqual(net.addresses('1.1.1.1, 1.1.1.1'),['1.1.1.1'])
        for bad in ['-c 1','0.0.0.0','224.0.0.1','1.1.1.1;exit','', ' '.join(f'1.1.1.{i}' for i in range(17))]:
            self.assertRaises(ValueError,net.addresses,bad)

    def test_formats(self):
        self.assertEqual(net.parse('bytes=32 time<1ms TTL=128',True),[.5])
        self.assertEqual(net.parse('число байт=32 время=27мс TTL=51',True),[27])
        self.assertEqual(net.parse('icmp_seq=0 ttl=64 time=1.53 ms',False),[1.53])
        self.assertEqual(net.parse('Destination host unreachable.',True),[])

    def test_timeout(self):
        self.assertIsNone(net.run([sys.executable,'-c','import time;time.sleep(10)'],threading.Event(),.15))

    def test_panel(self):
        app=desktop.QApplication.instance() or desktop.QApplication([])
        w=desktop.Panel(True)
        w.show()
        def wait(predicate):
            limit=time.monotonic()+5
            while not predicate():
                app.processEvents()
                time.sleep(.005)
                self.assertLess(time.monotonic(),limit)
        counts={}
        def fake(args,*rest):
            ip=args[-1]
            counts[ip]=counts.get(ip,0)+1
            return '1 packets transmitted' if counts[ip]==2 else 'time=14.0 ms'
        with patch.object(net,'gateway',return_value='192.168.1.1'), patch.object(net,'WIN',False), patch.object(net,'run',side_effect=fake):
            app.processEvents()
            self.assertFalse(counts)
            w.button.click()
            wait(lambda:w.rows[1][-1].text()=='1 / 1')
            wait(lambda:w.job is None)
            self.assertEqual(len(counts),11)
            self.assertEqual(len(w.history),1)
            w.targets=['1.1.1.1']
            w.button.click()
            w.button.click()
            wait(lambda:w.job is None)
            self.assertEqual(len(w.history),1)
            w.selector.setCurrentIndex(1)
            self.assertEqual(len(w.rows),11)
            self.assertEqual([x.text() for x in w.rows[1]],['1.1.1.1','14.0 мс','25 %','3 / 4'])
            w.selector.setCurrentIndex(0)
            self.assertEqual(len(w.rows),2)
            w.hide()
            w.menu.actions()[0].trigger()
            self.assertTrue(w.isVisible())
            w.shutdown()
            w.hide()
