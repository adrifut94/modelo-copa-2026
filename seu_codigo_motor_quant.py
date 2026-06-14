"""
SISTEMA QUANTITATIVO DE PRECIFICAÇÃO E ARBITRAGEM DE FUTEBOL - COPA DO MUNDO 2026
Módulo de Cálculo (Engine Quantitativo). Pronto para Integração com Front-End e Hospedagem.
"""

import math
from typing import List, Dict, Tuple, Any, Optional


class QuantitativePredictorEngine:
    """
    Motor quantitativo principal para calibração de valores de mercado,
    cálculo de densidades probabilísticas via Poisson Bivariado e identificação de EV+.
    """

    def __init__(self, alpha0: float = 1.25, beta: float = 0.25, gamma: float = 0.30):
        """
        Inicializa os coeficientes estruturais do modelo.
        :param alpha0: Intensidade basal média de gols na Copa do Mundo.
        :param beta: Coeficiente de elasticidade financeira das intensidades de gols.
        :param gamma: Fator de sensibilidade para penalização do coeficiente de Gini.
        """
        self.alpha0 = alpha0
        self.beta = beta
        self.gamma = gamma

    @staticmethod
    def calculate_gini(values: List[float]) -> float:
        """
        Calcula de forma exata e robusta o Coeficiente de Gini de uma lista de valores.
        """
        n = len(values)
        if n == 0 or sum(values) == 0:
            return 0.0

        sorted_values = sorted(values)
        numerator = sum((i + 1) * val for i, val in enumerate(sorted_values))
        denominator = n * sum(sorted_values)
        gini = (2.0 * numerator) / denominator - (n + 1.0) / n
        return max(0.0, min(gini, 1.0))

    def calibrate_squad_value(self, player_mvs: List[float], leagues: List[str]) -> float:
        """
        Aplica os multiplicadores de liga de origem e penalização de assimetria pelo Gini.
        """
        multipliers = {
            "EPL": 0.80,
            "TOP4": 1.00,
            "SPL_SEC": 0.85,
            "AMERICAS": 1.25,
            "EMERGING": 1.50
        }

        calibrated_mvs = []
        for mv, league in zip(player_mvs, leagues):
            mult = multipliers.get(league, 1.00)
            calibrated_mvs.append(mv * mult)

        gini_coeff = self.calculate_gini(calibrated_mvs)

        g_opt = 0.40
        if gini_coeff <= g_opt:
            penalty = 1.0
        else:
            penalty = 1.0 - self.gamma * ((gini_coeff - g_opt) ** 2)

        total_calibrated_value = sum(calibrated_mvs)
        return max(0.001, total_calibrated_value * penalty)

    @staticmethod
    def _bivariate_poisson_pmf(x: int, y: int, lambda_a: float, lambda_b: float, lambda_d: float) -> float:
        """
        Calcula a densidade de probabilidade de Poisson bivariada exata para um placar (x, y).
        """
        term_exp = math.exp(-(lambda_a + lambda_b + lambda_d))
        summation = 0.0
        for k in range(min(x, y) + 1):
            num = (lambda_d ** k) * (lambda_a ** (x - k)) * (lambda_b ** (y - k))
            den = math.factorial(k) * math.factorial(x - k) * math.factorial(y - k)
            summation += num / den
        return term_exp * summation

    def compute_model_probabilities(self, mv_a_adj: float, mv_b_adj: float, lambda_d: float = 0.08) -> Tuple[float, float, float]:
        """
        Transforma a razão dos MVs ajustados em probabilidades 1X2 via Poisson Bivariada.
        """
        ratio = mv_a_adj / mv_b_adj

        lambda_a = self.alpha0 * (ratio ** self.beta)
        lambda_b = self.alpha0 * ((1.0 / ratio) ** self.beta)

        p_win = 0.0
        p_draw = 0.0
        p_loss = 0.0
        max_goals = 11

        for x in range(max_goals):
            for y in range(max_goals):
                p_xy = self._bivariate_poisson_pmf(x, y, lambda_a, lambda_b, lambda_d)
                if x > y:
                    p_win += p_xy
                elif x == y:
                    p_draw += p_xy
                else:
                    p_loss += p_xy

        total_p = p_win + p_draw + p_loss
        return p_win / total_p, p_draw / total_p, p_loss / total_p

    @staticmethod
    def devig_power_method(odds: Tuple[float, float, float]) -> Tuple[List[float], float]:
        """
        Remove o overround das odds utilizando o Power Method.
        """
        pi = [1.0 / o for o in odds]
        low, high = 0.01, 15.0
        k = 1.0
        for _ in range(100):
            k = (low + high) / 2.0
            sum_prob = sum(p ** (1.0 / k) for p in pi)
            if abs(sum_prob - 1.0) < 1e-12:
                break
            if sum_prob > 1.0:
                high = k
            else:
                low = k
        return [p ** (1.0 / k) for p in pi], k

    @staticmethod
    def devig_shin_method(odds: Tuple[float, float, float], max_iter: int = 1500, tol: float = 1e-12) -> Tuple[List[float], float]:
        """
        Remove o overround das odds utilizando o Shin Method.
        """
        pi = [1.0 / o for o in odds]
        sum_pi = sum(pi)

        z = 0.0
        for _ in range(max_iter):
            z_prev = z
            terms_sum = sum(math.sqrt(z**2 + 4 * (1.0 - z) * (p**2 / sum_pi)) for p in pi)
            z = terms_sum - 2.0
            if abs(z - z_prev) < tol:
                break

        fair_probs = []
        for p in pi:
            num = math.sqrt(z**2 + 4 * (1.0 - z) * (p**2 / sum_pi)) - z
            den = 2.0 * (1.0 - z)
            fair_probs.append(num / den if den != 0.0 else p / sum_pi)

        sum_fair = sum(fair_probs)
        return [f / sum_fair for f in fair_probs], z


class PortfolioRiskManager:
    """
    Gerencia as regras de exposição financeira e aplica o Critério de Kelly Fracionado.
    """
    @staticmethod
    def apply_kelly(p_model: float, odd: float, ev: float, category_odd: float) -> Tuple[float, float]:
        if ev <= 0.0:
            return 0.0, 0.0

        raw_kelly = ev / (odd - 1.0)

        if category_odd >= 3.50:
            fraction = 0.10
        else:
            fraction = 0.20

        return max(0.0, raw_kelly * fraction), fraction


def execute_match_arbitrage_pipeline(
    team_a: str, team_b: str,
    squad_a_mv: List[float], squad_a_leagues: List[str],
    squad_b_mv: List[float], squad_b_leagues: List[str],
    odds_1x2: Tuple[float, float, float],
    ev_threshold: float = 0.04
) -> Dict[str, Any]:
    """
    Orquestra a calibração de dados, predição e análise quantitativa de arbitragem.
    Função principal chamada pela interface Streamlit.
    """
    engine = QuantitativePredictorEngine()

    adj_mv_a = engine.calibrate_squad_value(squad_a_mv, squad_a_leagues)
    adj_mv_b = engine.calibrate_squad_value(squad_b_mv, squad_b_leagues)

    gini_a = engine.calculate_gini(squad_a_mv)
    gini_b = engine.calculate_gini(squad_b_mv)

    p_model_win, p_model_draw, p_model_loss = engine.compute_model_probabilities(adj_mv_a, adj_mv_b, lambda_d=0.08)
    model_probs = [p_model_win, p_model_draw, p_model_loss]

    fair_power, k_power = engine.devig_power_method(odds_1x2)
    fair_shin, z_shin = engine.devig_shin_method(odds_1x2)

    fair_consensus = [(fair_power[i] + fair_shin[i]) / 2.0 for i in range(3)]

    analysis_results = []
    outcomes_labels = ["1", "X", "2"]

    for i, label in enumerate(outcomes_labels):
        odd = odds_1x2[i]
        p_model = model_probs[i]
        p_fair = fair_consensus[i]

        ev = (p_model * odd) - 1.0
        is_value = ev >= ev_threshold and p_model > p_fair

        stake, k_frac = PortfolioRiskManager.apply_kelly(p_model, odd, ev, odd) if is_value else (0.0, 0.0)

        analysis_results.append({
            "outcome": label,
            "odd": odd,
            "p_model": p_model,
            "p_fair_power": fair_power[i],
            "p_fair_shin": fair_shin[i],
            "p_fair_consensus": p_fair,
            "ev": ev,
            "is_value": is_value,
            "recommended_stake": stake,
            "kelly_fraction_used": k_frac
        })

    return {
        "teams": (team_a, team_b),
        "mv_raw": (sum(squad_a_mv), sum(squad_b_mv)),
        "mv_adjusted": (adj_mv_a, adj_mv_b),
        "gini_indices": (gini_a, gini_b),
        "odds_overround": sum(1.0 / o for o in odds_1x2) - 1.0,
        "results": analysis_results
    }