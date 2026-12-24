package de.fox.testpilot;

import android.content.Context;

import androidx.annotation.NonNull;
import androidx.work.Worker;
import androidx.work.WorkerParameters;

/**
 * Nach dem Ende einer Bewerbungsphase: erinnert daran, die E-Mails (auch den Spam-Ordner) zu prüfen
 * und unter „Bewerbungen“ einzutragen, ob man ausgewählt wurde. Meldet sich nur, wenn noch Bewerbungen offen sind.
 */
public class ResultWorker extends Worker {

    public ResultWorker(@NonNull Context context, @NonNull WorkerParameters params) {
        super(context, params);
    }

    @NonNull
    @Override
    public Result doWork() {
        try {
            Context c = getApplicationContext();
            String key = getInputData().getString("key");
            String shop = getInputData().getString("shop");
            int stage = getInputData().getInt("stage", 1);
            if (key == null || shop == null) return Result.success();
            int[] total = { 0 };
            String who = PilotChecker.openResults(c, shop, total);
            if (total[0] == 0) return Result.success();
            boolean multi = PilotChecker.persons(c).length() > 1;
            String count = multi ? "Noch offen: " + who + "."
                    : (total[0] == 1 ? "1 Bewerbung ist noch offen." : total[0] + " Bewerbungen sind noch offen.");
            String title = stage == 1 ? "📬 " + shop + ": Bewerbungsphase vorbei" : "📬 Schon Post von " + shop + "?";
            String body = (stage == 1
                    ? "Ausgewählte Testpiloten bekommen eine E-Mail. Schau in dein Postfach und auch in den Spam-Ordner. "
                    : "Falls noch keine E-Mail gekommen ist: Schau auch im Spam-Ordner nach. ")
                    + count + " Tippe hier und trag ein, ob du ausgewählt wurdest.";
            PilotChecker.showNotification(c, 760 + (key.equals("mm") ? 0 : 10) + stage, title, body, false, "app:apps");
            PilotChecker.history(c, "📬 " + shop + ": Erinnerung – E-Mails prüfen (" + total[0] + " offen)");
        } catch (Exception ignored) {
        }
        return Result.success();
    }
}
