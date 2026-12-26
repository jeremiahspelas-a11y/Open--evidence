import tempfile
import unittest
from pathlib import Path
from defusedxml.common import DTDForbidden
from grants import extract, summarize

HEADER='<Return xmlns="http://www.irs.gov/efile"><ReturnHeader><TaxPeriodBeginDt>2023-07-01</TaxPeriodBeginDt><TaxPeriodEndDt>2024-06-30</TaxPeriodEndDt><Filer><EIN>111111111</EIN><BusinessName><BusinessNameLine1Txt>DEMO CHARITY</BusinessNameLine1Txt></BusinessName></Filer></ReturnHeader><ReturnData><IRS990/>'
END='</ReturnData></Return>'
ROW='<RecipientTable><RecipientBusinessName><BusinessNameLine1Txt>DEMO RECIPIENT</BusinessNameLine1Txt></RecipientBusinessName><RecipientEIN>222222222</RecipientEIN><CashGrantAmt>100</CashGrantAmt><NonCashAssistanceAmt>50</NonCashAssistanceAmt><USAddress><AddressLine1Txt>DO NOT EXPORT</AddressLine1Txt></USAddress></RecipientTable>'
URL='https://example.org/filing.xml'

class GrantsTests(unittest.TestCase):
    def run_xml(self, xml):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'file.xml'; p.write_text(xml)
            return extract(p,URL)
    def test_namespace_and_repeated_recipient(self):
        r=self.run_xml(HEADER+'<IRS990ScheduleI>'+ROW+ROW+'</IRS990ScheduleI>'+END)
        self.assertEqual(len(r['rows']),2)
        self.assertNotIn('DO NOT EXPORT',str(r))
        s=summarize(r)['recipients'][0]
        self.assertEqual((s['cash_known_usd'],s['noncash_known_usd']),(200,100))
        self.assertEqual(len(set(s['locators'])),2)
    def test_skip_individual_and_no_ein(self):
        r=self.run_xml(HEADER+'<IRS990ScheduleI>'+ROW.replace('222222222','')+'<GrantsOtherAsstToIndivUSGrp><CashGrantAmt>123</CashGrantAmt></GrantsOtherAsstToIndivUSGrp></IRS990ScheduleI>'+END)
        self.assertEqual(r['omitted_rows'],1)
        self.assertEqual(r['rows'],[])
    def test_unknown_not_zero(self):
        r=self.run_xml(HEADER+'<IRS990ScheduleI>'+ROW.replace('<CashGrantAmt>100</CashGrantAmt>','')+'</IRS990ScheduleI>'+END)
        self.assertIsNone(r['rows'][0]['cash_usd'])
        self.assertEqual(summarize(r)['recipients'][0]['cash_unknown_rows'],1)
    def test_no_schedule(self):
        self.assertFalse(self.run_xml(HEADER+END)['schedule_i_present'])
    def test_archive_requires_member(self):
        with self.assertRaises(ValueError):
            extract('missing.xml','https://example.org/batch.zip')
    def test_reject_bad_amount(self):
        with self.assertRaises(ValueError):
            self.run_xml(HEADER+'<IRS990ScheduleI>'+ROW.replace('>100<','>oops<')+'</IRS990ScheduleI>'+END)
    def test_reject_dtd(self):
        with self.assertRaises(DTDForbidden):
            self.run_xml('<!DOCTYPE Return [<!ENTITY e SYSTEM "file:///etc/passwd">]>'+HEADER+END)
    def test_reject_duplicate_schedule(self):
        with self.assertRaises(ValueError):
            self.run_xml(HEADER+'<IRS990ScheduleI/><IRS990ScheduleI/>'+END)
if __name__=='__main__':
    unittest.main()
