// SPDX-License-Identifier: Apache-2.0
package com.android.internal.telephony;

import static org.junit.Assert.assertArrayEquals;
import static org.junit.Assert.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

import android.os.SystemProperties;
import android.telephony.SubscriptionInfo;
import android.telephony.SubscriptionManager;
import android.telephony.data.DataCallResponse;

import com.android.internal.telephony.analytics.TelephonyAnalytics;

import java.lang.reflect.Field;
import java.lang.reflect.Method;

import org.junit.After;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 37, manifest = Config.NONE)
public class SamsungHal14MtuTest {
    private static final String DEVICE_PROP = "ro.product.system.device";

    @After
    public void tearDown() {
        SystemProperties.set(DEVICE_PROP, "");
    }

    @Test
    public void unpackSamsungHal14Mtu_handlesIpv4Ipv6DualStackAndInvalidValues() {
        // China Unicom IPv4 default data call (cid=1, rmnet_data0): 1300
        assertArrayEquals(new int[]{1300, 1300, 1300}, RILUtils.unpackSamsungHal14Mtu(1300));
        // China Unicom IPv6 IMS PDN (cid=2, rmnet_data1): (1300 << 16) | 0 = 85196800
        assertArrayEquals(new int[]{1300, 0, 1300}, RILUtils.unpackSamsungHal14Mtu(85196800));
        // Dual-stack IPv4v6 with distinct MTUs: v4=1300, v6=1400
        assertArrayEquals(
                new int[]{1400, 1300, 1400},
                RILUtils.unpackSamsungHal14Mtu((1400 << 16) | 1300));
        // Low IPv4 MTU (< 1280) must never leak into IPv6 fallback MTU
        assertArrayEquals(new int[]{0, 576, 0}, RILUtils.unpackSamsungHal14Mtu(576));
        assertArrayEquals(
                new int[]{1300, 576, 1300},
                RILUtils.unpackSamsungHal14Mtu((1300 << 16) | 576));
        // Unset or negative values fall back to 0
        assertArrayEquals(new int[]{0, 0, 0}, RILUtils.unpackSamsungHal14Mtu(0));
        assertArrayEquals(new int[]{0, 0, 0}, RILUtils.unpackSamsungHal14Mtu(-1));
        // Out-of-bounds halves are rejected cleanly
        assertArrayEquals(new int[]{0, 0, 0}, RILUtils.unpackSamsungHal14Mtu(0x7FFFFFFF));
        assertArrayEquals(new int[]{0, 0, 0}, RILUtils.unpackSamsungHal14Mtu((1200 << 16) | 400));
    }

    @Test
    public void convertHalDataCallResult_gatesUnpackingToBeyond2qlte() {
        android.hardware.radio.V1_4.SetupDataCallResult hal =
                new android.hardware.radio.V1_4.SetupDataCallResult();
        hal.cid = 2;
        hal.active = 2;
        hal.type = android.hardware.radio.V1_4.PdpProtocolType.IPV6;
        hal.ifname = "rmnet_data1";
        hal.mtu = 85196800;

        SystemProperties.set(DEVICE_PROP, "beyond2qlte");
        DataCallResponse unpacked = RILUtils.convertHalDataCallResult(hal);
        assertEquals(1300, unpacked.getMtu());
        assertEquals(0, unpacked.getMtuV4());
        assertEquals(1300, unpacked.getMtuV6());

        SystemProperties.set(DEVICE_PROP, "generic");
        DataCallResponse passthrough = RILUtils.convertHalDataCallResult(hal);
        assertEquals(85196800, passthrough.getMtu());
        assertEquals(85196800, passthrough.getMtuV4());
        assertEquals(85196800, passthrough.getMtuV6());
    }

    @Test
    public void telephonyAnalyticsGetSubId_handlesEmptySimSlotWithoutNpe() throws Exception {
        sun.misc.Unsafe unsafe = getUnsafe();
        TelephonyAnalytics analytics =
                (TelephonyAnalytics) unsafe.allocateInstance(TelephonyAnalytics.class);
        SubscriptionManager sm = mock(SubscriptionManager.class);
        setField(TelephonyAnalytics.class, analytics, "mSlotIndex", 1);
        setField(TelephonyAnalytics.class, analytics, "mSubscriptionManager", null);

        Method getSubId = TelephonyAnalytics.class.getDeclaredMethod("getSubId");
        getSubId.setAccessible(true);
        assertEquals(SubscriptionManager.INVALID_SUBSCRIPTION_ID, (int) getSubId.invoke(analytics));

        when(sm.getActiveSubscriptionInfoForSimSlotIndex(1)).thenReturn(null);
        setField(TelephonyAnalytics.class, analytics, "mSubscriptionManager", sm);
        assertEquals(SubscriptionManager.INVALID_SUBSCRIPTION_ID, (int) getSubId.invoke(analytics));

        SubscriptionInfo active = mock(SubscriptionInfo.class);
        when(active.getSubscriptionId()).thenReturn(1);
        when(sm.getActiveSubscriptionInfoForSimSlotIndex(0)).thenReturn(active);
        setField(TelephonyAnalytics.class, analytics, "mSlotIndex", 0);
        assertEquals(1, (int) getSubId.invoke(analytics));
    }

    private static sun.misc.Unsafe getUnsafe() throws Exception {
        Field f = sun.misc.Unsafe.class.getDeclaredField("theUnsafe");
        f.setAccessible(true);
        return (sun.misc.Unsafe) f.get(null);
    }

    private static void setField(Class<?> cls, Object target, String name, Object val)
            throws Exception {
        Field f = cls.getDeclaredField(name);
        f.setAccessible(true);
        f.set(target, val);
    }
}
