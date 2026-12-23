// SPDX-License-Identifier: Apache-2.0
package com.android.internal.telephony;

import static org.junit.Assert.*;
import static org.mockito.Mockito.*;
import static org.robolectric.Shadows.shadowOf;

import android.os.AsyncResult;
import android.os.Looper;
import android.os.Message;
import android.os.SystemClock;
import android.telephony.AccessNetworkConstants;
import android.telephony.CellIdentityLte;
import android.telephony.CellInfo;
import android.telephony.CellInfoLte;
import android.telephony.CellSignalStrengthCdma;
import android.telephony.CellSignalStrengthGsm;
import android.telephony.CellSignalStrengthLte;
import android.telephony.CellSignalStrengthNr;
import android.telephony.CellSignalStrengthTdscdma;
import android.telephony.CellSignalStrengthWcdma;
import android.telephony.NetworkRegistrationInfo;
import android.telephony.ServiceState;
import android.telephony.SignalStrength;
import android.telephony.TelephonyManager;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.annotation.Config;

@RunWith(RobolectricTestRunner.class)
@Config(sdk = 37, manifest = Config.NONE)
public class LteSignalFallbackTest {
    private Phone phone;
    private LteSignalFallback fallback;
    private final List<SignalStrength> results = new ArrayList<>();
    private final List<Message> requests = new ArrayList<>();
    private int screenEvent;

    @Before public void setup() {
        phone = mock(Phone.class);
        when(phone.getLooper()).thenReturn(Looper.getMainLooper());
        when(phone.getSubId()).thenReturn(1);
        DeviceStateMonitor monitor = mock(DeviceStateMonitor.class);
        when(phone.getDeviceStateMonitor()).thenReturn(monitor);
        when(phone.getSignalStrengthController()).thenReturn(mock(SignalStrengthController.class));
        doAnswer(i -> { screenEvent = i.getArgument(1); return null; })
                .when(monitor).registerForScreenStateChanged(any(), anyInt(), isNull());
        doAnswer(i -> { requests.add(i.getArgument(1)); return null; })
                .when(phone).requestCellInfoUpdate(isNull(), any());
        fallback = new LteSignalFallback(phone, results::add);
        attach(100);
        screen(true);
    }

    @After public void cleanup() {
        if (fallback != null) fallback.dispose();
    }

    private static CellIdentityLte identity(int id) {
        return new CellIdentityLte(id, 15, 10, 1850, new int[]{3}, 10000, "460", "01",
                null, null, List.of(), null);
    }

    private void attach(int id) {
        ServiceState state = new ServiceState();
        state.setVoiceRegState(ServiceState.STATE_OUT_OF_SERVICE);
        if (id != 0) {
            state.setDataRegState(ServiceState.STATE_IN_SERVICE);
            state.addNetworkRegistrationInfo(new NetworkRegistrationInfo.Builder()
                    .setDomain(NetworkRegistrationInfo.DOMAIN_PS)
                    .setTransportType(AccessNetworkConstants.TRANSPORT_TYPE_WWAN)
                    .setRegistrationState(NetworkRegistrationInfo.REGISTRATION_STATE_HOME)
                    .setAccessNetworkTechnology(TelephonyManager.NETWORK_TYPE_LTE)
                    .setCellIdentity(identity(id)).build());
        }
        when(phone.getServiceState()).thenReturn(state);
        fallback.onServiceStateChanged(state);
    }

    private void screen(boolean on) {
        Message msg = fallback.obtainMessage(screenEvent);
        AsyncResult.forMessage(msg, on, null);
        fallback.handleMessage(msg);
    }

    private static CellInfoLte cell(int id, int rsrp) {
        CellInfoLte c = new CellInfoLte();
        c.setCellIdentity(identity(id));
        c.setRegistered(true);
        c.setTimeStamp(TimeUnit.MILLISECONDS.toNanos(SystemClock.elapsedRealtime()));
        c.setCellSignalStrength(new CellSignalStrengthLte(-63, rsrp, -10,
                CellInfo.UNAVAILABLE, CellInfo.UNAVAILABLE, 0));
        return c;
    }

    private void respond(CellInfoLte... cells) {
        Message msg = requests.remove(0);
        AsyncResult.forMessage(msg, List.of(cells), null);
        fallback.handleMessage(msg);
    }

    @Test public void psOnlyUsesServingCellAndCarrierLevels() {
        CellInfoLte serving = cell(100, -94);
        respond(cell(200, -70), serving);
        SignalStrength signal = results.get(0);
        signal.updateLevel(null, phone.getServiceState());
        assertEquals(-94, signal.getDbm());
        assertTrue(signal.getLevel() > 0);
        assertNotSame(serving.getCellSignalStrength(),
                signal.getCellSignalStrengths(CellSignalStrengthLte.class).get(0));
        assertFalse(fallback.acceptRadioSignal(new SignalStrength()));
        attach(0);
        assertTrue(results.get(1).getCellSignalStrengths().isEmpty());
    }

    @Test public void dropsNeighborsInvalidAndStaleReadings() {
        CellInfoLte neighbor = cell(100, -71);
        neighbor.setRegistered(false);
        CellInfoLte stale = cell(100, -85);
        stale.setTimeStamp(TimeUnit.MILLISECONDS.toNanos(SystemClock.elapsedRealtime() - 30000));
        respond(neighbor, cell(300, -78), cell(100, CellInfo.UNAVAILABLE), stale);
        assertTrue(results.isEmpty());
    }

    @Test public void cannotReviveOldCellOrSubscription() {
        attach(200);
        respond(cell(100, -88));
        shadowOf(Looper.getMainLooper()).idleFor(2, TimeUnit.SECONDS);
        when(phone.getSubId()).thenReturn(2);
        respond(cell(200, -88));
        assertTrue(results.isEmpty());
    }

    @Test public void normalRadioWinsAndStopsRefresh() {
        SignalStrength normal = new SignalStrength(new CellSignalStrengthCdma(),
                new CellSignalStrengthGsm(), new CellSignalStrengthWcdma(),
                new CellSignalStrengthTdscdma(), cell(100, -137).getCellSignalStrength(),
                new CellSignalStrengthNr());
        normal.updateLevel(null, phone.getServiceState());
        assertEquals(0, normal.getLevel());
        assertTrue(fallback.acceptRadioSignal(normal));
        respond(cell(100, -85));
        shadowOf(Looper.getMainLooper()).idleFor(61, TimeUnit.SECONDS);
        assertTrue(results.isEmpty());
        assertTrue(requests.isEmpty());
    }

    @Test public void screenOffStopsPollingAndDetachDiscardsResults() {
        screen(false);
        respond(cell(100, -90));
        shadowOf(Looper.getMainLooper()).idleFor(61, TimeUnit.SECONDS);
        assertTrue(requests.isEmpty());
        screen(true);
        assertEquals(1, requests.size());
        attach(0);
        respond(cell(100, -88));
        assertEquals(2, results.size());
        assertTrue(results.get(1).getCellSignalStrengths().isEmpty());
    }

    @Test public void refreshesOnlyWhileVisibleAndClearsOnTimeout() {
        respond(cell(100, -86));
        shadowOf(Looper.getMainLooper()).idleFor(19, TimeUnit.SECONDS);
        assertTrue(requests.isEmpty());
        shadowOf(Looper.getMainLooper()).idleFor(1, TimeUnit.SECONDS);
        respond(cell(100, -110));
        assertEquals(-110, results.get(1).getDbm());
        shadowOf(Looper.getMainLooper()).idleFor(20, TimeUnit.SECONDS);
        Message msg = requests.remove(0);
        AsyncResult.forMessage(msg, null, new RuntimeException("modem timeout"));
        fallback.handleMessage(msg);
        assertTrue(results.get(2).getCellSignalStrengths().isEmpty());
    }

    @Test public void ignoresLateResponseAfterRadioResetAndReacquires() {
        fallback.reset();
        respond(cell(100, -86));
        assertTrue(results.isEmpty());
        attach(100);
        shadowOf(Looper.getMainLooper()).idleFor(2, TimeUnit.SECONDS);
        respond(cell(100, -111));
        assertEquals(-111, results.get(0).getDbm());
    }

    @Test public void noPollingAfterDisposeOrWithoutService() {
        attach(0);
        respond(cell(100, -95));
        screen(true);
        shadowOf(Looper.getMainLooper()).idleFor(60, TimeUnit.SECONDS);
        assertTrue(results.isEmpty());
        assertTrue(requests.isEmpty());
        attach(100);
        fallback.dispose();
        shadowOf(Looper.getMainLooper()).idleFor(60, TimeUnit.SECONDS);
        assertTrue(requests.isEmpty());
    }
}
