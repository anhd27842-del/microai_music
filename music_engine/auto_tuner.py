"""AutoTuner - tự động điều chỉnh temperature/rep_penalty."""


class AutoTuner:
    @staticmethod
    def tune(spec, model_best_loss=None, user_temp=None, user_rep=None, plan=None):
        base_temp = {
            "boss": 0.95, "dồn dập": 0.98, "chiến": 0.95, "epic": 0.90,
            "rock": 0.92, "sôi động": 0.92, "jazz": 0.98, "blues": 0.95,
            "cổ điển": 0.85, "vui": 0.90, "lãng mạn": 0.88, "chill": 0.88,
            "buồn": 0.85, "mưa": 0.85, "đêm": 0.85, "thư giãn": 0.86,
            "nhẹ nhàng": 0.86, "huyền bí": 0.95,
        }.get(spec.mood, 0.90)

        loss_boost = extra_rep = 0.0
        if model_best_loss is not None:
            if model_best_loss < 0.05:
                loss_boost, extra_rep = +0.12, +0.08
            elif model_best_loss < 0.10:
                loss_boost, extra_rep = +0.08, +0.05
            elif model_best_loss < 0.20:
                loss_boost, extra_rep = +0.04, +0.03
            elif model_best_loss > 0.40:
                loss_boost, extra_rep = -0.10, -0.05  # Giảm sáng tạo, bám sát thang âm

        plan_boost = plan_rep = 0.0
        if plan:
            if plan.avoid_repetition_level > 0.6:
                plan_boost, plan_rep = +0.06, +0.06
            elif plan.avoid_repetition_level < 0.4:
                plan_boost, plan_rep = -0.04, -0.04

        base_rep = 1.12 + 0.08 * spec.energy + extra_rep + plan_rep
        final_temp = (user_temp if user_temp is not None
                      else (base_temp + loss_boost + plan_boost))
        final_rep = user_rep if user_rep is not None else base_rep
        final_temp = max(0.5, min(1.4, final_temp))
        final_rep = max(1.05, min(1.40, final_rep))

        top_p = 0.92 if final_temp <= 1.0 else (0.95 if final_temp <= 1.15 else 0.97)
        top_k = 40 if final_temp <= 1.0 else 50
        no_repeat = 4 if final_temp <= 1.0 else (5 if final_temp <= 1.15 else 6)

        return {
            "temperature": round(final_temp, 3),
            "rep_penalty": round(final_rep, 3),
            "top_p": top_p,
            "top_k": top_k,
            "no_repeat_ngram_size": no_repeat,
            "base_temp": base_temp,
            "base_rep": base_rep,
            "loss_boost": loss_boost,
            "extra_rep": extra_rep,
            "plan_boost": plan_boost,
            "plan_rep": plan_rep,
        }