// SPDX-License-Identifier: Apache-2.0
package com.android.carrierconfig;

import static org.junit.Assert.*;

import android.content.res.XmlBlock;
import android.content.res.XmlResourceParser;
import android.os.PersistableBundle;
import android.service.carrier.CarrierIdentifier;
import android.telephony.CarrierConfigManager;
import android.util.Xml;

import java.io.InputStream;
import java.util.zip.ZipFile;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.xmlpull.v1.XmlPullParser;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 37, manifest = Config.NONE)
public class CommonCarrierConfigTest {
    private static final String VOLTE = CarrierConfigManager.KEY_CARRIER_VOLTE_AVAILABLE_BOOL;
    private static final String IMS_APN =
            CarrierConfigManager.KEY_USE_DEFAULT_IMS_APN_WHEN_ABSENT_BOOL;

    private static PersistableBundle overlay(String plmn, int cid) throws Exception {
        CarrierIdentifier id = new CarrierIdentifier(plmn.substring(0, 3), plmn.substring(3),
                null, null, null, null, cid, cid);
        try (ZipFile apk = new ZipFile(System.getProperty("carrier.overlay.apk"));
             InputStream in = apk.getInputStream(apk.getEntry("res/xml/vendor.xml"));
             XmlBlock xml = new XmlBlock(in.readAllBytes());
             XmlResourceParser parser = xml.newParser()) {
            return DefaultCarrierConfigService.readConfigFromXml(parser, id, "");
        }
    }

    private static void checkVoice(int cid, String... plmns) throws Exception {
        for (String plmn : plmns) {
            PersistableBundle b = overlay(plmn, cid);
            assertTrue(plmn, b.getBoolean(VOLTE));
            assertFalse(plmn, b.getBoolean("imsvoice.audio_evs_support_bool", true));
            if (cid == 1436) assertTrue(plmn, b.getBoolean(IMS_APN));
            assertEquals(plmn, cid == 1436 ? 3 : 2, b.size());
        }
    }

    @Test public void mainlandNetworks() throws Exception {
        checkVoice(1435, "46000", "46002", "46004", "46007", "46008");
        checkVoice(1436, "46001", "46006", "46009");
        checkVoice(2237, "46003", "46011");
        checkVoice(-1, "46012", "46013", "46015");
    }

    @Test public void selectedNetworksWithLeadingZeroes() throws Exception {
        checkVoice(767, "45412", "45413");
        checkVoice(761, "45406", "45415", "45417");
        checkVoice(1614, "45501", "45504");
        checkVoice(1884, "46692");
        checkVoice(1881, "46601", "46602", "46603");
        checkVoice(2429, "44011");
        checkVoice(1097, "52001");
        checkVoice(1098, "52003");
        checkVoice(31, "52502");
        checkVoice(1628, "50212");
        checkVoice(718, "23430", "23486");
        checkVoice(1505, "23420", "23494", "23594");
        checkVoice(2395, "26201", "26206");
        checkVoice(2397, "26202");
        checkVoice(1345, "50501", "50539", "50571", "50572");
    }

    @Test public void leavesUnlistedAndAmbiguousSimsAlone() throws Exception {
        assertTrue(overlay("46000", 2427).isEmpty()); // JD Mobile
        assertTrue(overlay("46001", -1).isEmpty());
        assertTrue(overlay("46015", 2427).isEmpty());
        assertTrue(overlay("46060", -1).isEmpty());
        assertTrue(overlay("20404", 2237).isEmpty());
        assertTrue(overlay("45412", -1).isEmpty());
        assertTrue(overlay("45412", 761).isEmpty());
        assertTrue(overlay("52501", 31).isEmpty());
        assertTrue(overlay("46611", 1884).isEmpty());
        assertTrue(overlay("262001", 2395).isEmpty());
        assertTrue(overlay("310410", 1187).isEmpty());
        assertTrue(overlay("99999", -1).isEmpty());
    }

    @Test public void preservesPlatformVoiceAndProvisioningRules() throws Exception {
        try (ZipFile apk = new ZipFile(System.getProperty("carrier.platform.apk"))) {
            for (String pair : new String[]{"310260:1", "311480:1839", "44010:850",
                    "44020:1894", "45005:1891", "45008:1890", "45006:1892", "405854:2018"}) {
                String[] parts = pair.split(":");
                String prefix = "assets/carrier_config_carrierid_" + parts[1] + "_";
                assertTrue(pair, overlay(parts[0], Integer.parseInt(parts[1])).isEmpty());
                try (InputStream in = apk.getInputStream(apk.stream()
                        .filter(e -> e.getName().startsWith(prefix)).findFirst().orElseThrow())) {
                    XmlPullParser parser = Xml.newPullParser();
                    parser.setInput(in, "UTF-8");
                    PersistableBundle b =
                            DefaultCarrierConfigService.readConfigFromXml(parser, null, "");
                    assertTrue(pair, b.getBoolean(VOLTE));
                    if ("1839".equals(parts[1])) {
                        assertTrue(b.getBoolean("carrier_volte_provisioning_required_bool"));
                    }
                }
            }
        }
    }
}
