import pytest

from llm_abstract_homogenization.preprocess.text import normalize_text


@pytest.mark.parametrize(
    ("raw", "clean"),
    [
        ("First line\r\n  second\tline ", "First line second line"),
        ("<p>H<sub>2</sub>O is <b>water</b>.</p><br/>Next &amp; last.", "H2O is water. Next & last."),
        (r"We use \textbf{\emph{deep}} nets \cite{x1}, 5\% better.", "We use deep nets , 5% better."),
        (r"The $\alpha_1$ value in \LaTeX{}.", "The _1 value in LaTeX."),
        ("It costs $5 and $10 today.", "It costs $5 and $10 today."),
        ("Takes ~5 s with Prof~Novak.", "Takes ~5 s with Prof Novak."),
        ('<span class="x">Styled</span> <br /> <a href=page>link</a>', "Styled link"),
        ("Keep a<b and c>d as written.", "Keep a<b and c>d as written."),
        ("Significant (p&amp;lt;0.05) result.", "Significant (p<0.05) result."),
        (r"solutions. \\Afterwards, more.", "solutions. Afterwards, more."),
        (r"The {\it superior gyrus} and {\bf bold}.", "The superior gyrus and bold."),
        (r"users \newline This \par part speci-\linebreak fically", "users This part speci- fically"),
        ("co­operate\u0000 now​", "cooperate now"),
        ("Příliš žluťoučký kůň — „úpěl“; ódy?!", "Příliš žluťoučký kůň — „úpěl“; ódy?!"),
        ("český", "český"),
        ("If x < 5 and y > 3, stop.", "If x < 5 and y > 3, stop."),
    ],
)
def test_normalize_text(raw, clean):
    assert normalize_text(raw) == clean


@pytest.mark.parametrize("raw", [None, "", "   \n ", "<p></p>"])
def test_normalize_text_returns_none_for_nothing(raw):
    assert normalize_text(raw) is None
