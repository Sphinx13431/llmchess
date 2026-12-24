import unittest
from unittest.mock import patch

from llmchess import ChessGame, ModelInvocationError
from llmchess.cli import main, play_game


class StubProvider:
    def __init__(self, responses: list[str | Exception]) -> None:
        self.responses = iter(responses)
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        response = next(self.responses)
        if isinstance(response, Exception):
            raise response
        return response


class ChessCliTests(unittest.TestCase):
    def run_cli(
        self,
        moves: list[str],
        game: ChessGame | None = None,
        ai_provider: StubProvider | None = None,
    ) -> tuple[list[str], ChessGame]:
        output: list[str] = []
        inputs = iter(moves)
        current_game = game if game is not None else ChessGame()

        def read_input(_: str) -> str:
            try:
                return next(inputs)
            except StopIteration:
                raise EOFError from None

        play_game(current_game, read_input, output.append, ai_provider)
        return output, current_game

    def test_valid_uci_moves_are_played_and_quit_is_handled(self) -> None:
        output, game = self.run_cli(["e2e4", "e7e5", "quit"])

        self.assertEqual([move.uci for move in game.get_move_history()], ["e2e4", "e7e5"])
        self.assertIn("White played e4.", output)
        self.assertIn("Black played e5.", output)
        self.assertIn("Moves: 1. e4 e5", output)
        self.assertEqual(output[-1], "Game abandoned.")

    def test_invalid_moves_are_reported_without_changing_position(self) -> None:
        game = ChessGame()
        initial_fen = game.get_board_state().fen

        output, _ = self.run_cli(["e4", "e2e5", "quit"], game)

        self.assertIn("Malformed UCI move.", output)
        self.assertIn("Illegal move in the current position.", output)
        self.assertEqual(game.get_board_state().fen, initial_fen)
        self.assertEqual(game.get_move_history(), ())

    def test_game_ends_after_checkmate(self) -> None:
        output, game = self.run_cli(["f2f3", "e7e5", "g2g4", "d8h4", "e2e4"])

        self.assertEqual(len(game.get_move_history()), 4)
        self.assertIn("Black wins by checkmate (0-1).", output)
        result_index = output.index("Black wins by checkmate (0-1).")
        self.assertFalse(any(" to move " in line for line in output[result_index + 1 :]))

    def test_eof_abandons_game(self) -> None:
        output, game = self.run_cli([])

        self.assertEqual(game.get_move_history(), ())
        self.assertEqual(output[-1], "Input ended; game abandoned.")

    def test_ai_plays_black_after_human_move(self) -> None:
        provider = StubProvider(
            ['{"move":"e7e5","reasoning":"Contest the center."}']
        )

        output, game = self.run_cli(["e2e4", "quit"], ai_provider=provider)

        self.assertEqual(
            [move.uci for move in game.get_move_history()],
            ["e2e4", "e7e5"],
        )
        self.assertIn("Chess - human vs. AI (you are White)", output)
        self.assertIn("AI is thinking...", output)
        self.assertIn("AI played e5 (e7e5).", output)
        self.assertIn("AI reasoning: Contest the center.", output)
        self.assertEqual(len(provider.prompts), 1)

    def test_ai_checkmate_ends_the_cli_game(self) -> None:
        provider = StubProvider(
            [
                '{"move":"e7e5","reasoning":"Open the queen."}',
                '{"move":"d8h4","reasoning":"Deliver checkmate."}',
            ]
        )

        output, game = self.run_cli(
            ["f2f3", "g2g4"],
            ai_provider=provider,
        )

        self.assertEqual(
            [move.uci for move in game.get_move_history()],
            ["f2f3", "e7e5", "g2g4", "d8h4"],
        )
        self.assertIn("Black wins by checkmate (0-1).", output)
        self.assertEqual(len(provider.prompts), 2)

    def test_ai_failure_is_reported_and_game_stops_without_invalid_move(self) -> None:
        provider = StubProvider([ModelInvocationError("Ollama is unavailable")])
        game = ChessGame()
        expected_game = ChessGame()
        expected_game.execute_move("e2e4")
        expected_fen = expected_game.get_board_state().fen

        output, _ = self.run_cli(["e2e4"], game, provider)

        self.assertIn("AI turn failed (model_error):", output[-1])
        self.assertEqual(game.get_board_state().fen, expected_fen)
        self.assertEqual([move.uci for move in game.get_move_history()], ["e2e4"])

    def test_main_starts_game_with_ollama_provider(self) -> None:
        with (
            patch("llmchess.cli.OllamaProvider") as ollama_provider,
            patch("llmchess.cli.play_game") as play,
        ):
            main()

        ollama_provider.assert_called_once_with()
        play.assert_called_once_with(ai_provider=ollama_provider.return_value)


if __name__ == "__main__":
    unittest.main()
