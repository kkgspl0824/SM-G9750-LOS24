// SPDX-License-Identifier: Apache-2.0
package com.android.carrierconfig;

import static org.junit.Assert.*;

import android.os.PersistableBundle;
import android.service.carrier.CarrierIdentifier;
import android.telephony.CarrierConfigManager;
import android.util.Xml;

import java.io.FileInputStream;

import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;
import org.xmlpull.v1.XmlPullParser;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 37, manifest = Config.NONE)
public class UnicomConfigTest {
    private PersistableBundle read(String mnc, int cid) throws Exception {
        CarrierIdentifier id = new CarrierIdentifier("460", mnc, null, null, null, null, cid, cid);
        try (FileInputStream file = new FileInputStream(System.getProperty("carrier.overlay"))) {
            XmlPullParser parser = Xml.newPullParser();
            parser.setInput(file, "UTF-8");
            return DefaultCarrierConfigService.readConfigFromXml(parser, id, "");
        }
    }

    @Test public void enablesOnlyUnicomVoiceAndMissingImsProfile() throws Exception {
        PersistableBundle config = read("01", 1436);
        assertTrue(config.getBoolean(CarrierConfigManager.KEY_CARRIER_VOLTE_AVAILABLE_BOOL));
        assertTrue(config.getBoolean(CarrierConfigManager.KEY_USE_DEFAULT_IMS_APN_WHEN_ABSENT_BOOL));
        assertFalse(config.getBoolean("imsvoice.audio_evs_support_bool", true));
        assertEquals(3, config.size());
    }

    @Test public void leavesOtherCarriersAndUnidentifiedSimsAlone() throws Exception {
        assertTrue(read("03", 2237).isEmpty());
        assertTrue(read("01", -1).isEmpty());
    }
}
