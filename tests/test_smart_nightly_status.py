import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location('smart_status',Path(__file__).resolve().parents[1]/'core/smart-nightly-status.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
NOW=2000000000

def event(text, age=100, unit=m.SHORT):
 return {'MESSAGE':text,'__REALTIME_TIMESTAMP':str(int((NOW-age)*1000000)),'_SYSTEMD_UNIT':unit}

GOOD='✅ HDD, SSD y WD USB: pruebas SMART cortas terminadas sin errores; salud SMART correcta'

class SmartEvidenceTests(unittest.TestCase):
 def test_all_three_recent_required(self):
  self.assertEqual(m.evaluate([event(GOOD)],NOW)[0],0)
  for records in ([],[event(GOOD,31*3600)],[event(GOOD,-600)]):
   self.assertEqual(m.evaluate(records,NOW)[0],20)
 def test_new_failure_overrides_old_success(self):
  self.assertEqual(m.evaluate([event(GOOD,200),event('🔴 Salud SMART incorrecta en /dev/sda',100)],NOW)[0],20)
 def test_new_success_clears_previous_failure(self):
  self.assertEqual(m.evaluate([event('🔴 Fallo',200),event(GOOD,100)],NOW)[0],0)
 def test_usb_not_assumed_from_internal_disks(self):
  records=[event('✅ HDD Datos: prueba larga completada correctamente',unit=m.LONG),event('✅ SSD Sistema: prueba larga terminada y SMART correcto',unit=m.LONG)]
  code,text=m.evaluate(records,NOW);self.assertEqual(code,20);self.assertIn('USB WD',text)
 def test_monday_usb_short_completes_three_disk_evidence(self):
  records=[event('✅ HDD Datos: prueba larga completada correctamente',unit=m.LONG),event('✅ SSD Sistema: prueba larga terminada y SMART correcto',unit=m.LONG),event('✅ USB WD: prueba corta terminada sin errores; salud SMART correcta',unit=m.LONG)]
  self.assertEqual(m.evaluate(records,NOW)[0],0)
 def test_wrong_unit_and_service_success_not_evidence(self):
  self.assertEqual(m.evaluate([event(GOOD,unit='other.service'),event('Finished successfully')],NOW)[0],20)

if __name__=='__main__':unittest.main()
