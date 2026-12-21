package co.alvoraa.app;

import android.content.Intent;
import android.os.Bundle;

import androidx.activity.OnBackPressedCallback;

import com.getcapacitor.BridgeActivity;
import com.getcapacitor.PluginHandle;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        // Every time the Activity is created, before anything loads: delete the My HR
        // view's old data and any payslip file (SEC-10).
        PortalView.wipeAtStart(this);
        registerPlugin(MyHrPlugin.class);
        super.onCreate(savedInstanceState);
        getOnBackPressedDispatcher().addCallback(this, new OnBackPressedCallback(true) {
            @Override
            public void handleOnBackPressed() {
                MyHrPlugin my = myHr();
                if (my != null && my.goBack()) return;                 // the portal goes back inside itself
                if (my != null && my.showing()) {                      // then the Check in tab
                    my.backToCheckIn();
                    return;
                }
                setEnabled(false);                                     // then the app closes, as it always did
                getOnBackPressedDispatcher().onBackPressed();
            }
        });
    }

    private MyHrPlugin myHr() {
        PluginHandle handle = getBridge() == null ? null : getBridge().getPlugin("MyHr");
        return handle == null ? null : (MyHrPlugin) handle.getInstance();
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        if (requestCode == PortalView.PICK_REQUEST) {
            MyHrPlugin my = myHr();
            if (my != null) my.chooserResult(resultCode, data);
            return;
        }
        super.onActivityResult(requestCode, resultCode, data);
    }
}
