"""Conformance tests of the rule known-when-compiling (docs/spec/binding-time.md)."""

from mathterpiece.errors import CompileError

from ._shared import accepted, free, is_bound, mtpc, obj, pytest, rule, value


@rule("known-when-compiling")
class TestKnownWhenCompiling:
    def test_a_const_container(self):
        assert value("(real c const@(* 2 3)) (real v (+ c 1))", "v") == 7

    def test_a_const_container_whose_x_is_not_known(self):
        src = "((int (>= 0) (<= 5)) k 1) ((int (>= 0) (<= 5)) c const@k) (real m 0) "
        assert is_bound(src + "(real v (+ c 1))", "v")
        accepted(src + "(scene s (foreach i c (circle_ (r 1))))")

    @pytest.mark.parametrize(
        "src",
        [
            "(int n {0}) (scene s (foreach i n (circle_ (r 1))))",
            "(button b (move m (to 1) (duration {0})))",
            "(button b (move m (to 1) (duration 1) (lag {0})))",
            "(button b (in-order (rounds {0}) (move m (to 1) (duration 1))))",
            "(list[real] xs {{1 2}} (length {0}))",
            "(real x 1 (>= {0}))",
            "(list[real] xs {{1 2}}) (button b (move xs[{0}] (to 1) (duration 0)))",
            "(func f ((int x const@1)) x) (int v (f {0}))",
            "(motif g ((int ticks const@1)) (circle_ (r 1))) (scene s (g h (ticks {0})))",
        ],
    )
    def test_it_is_refused_where_a_known_value_is_needed(self, src):
        before = "(real m 0) (int k 2) (int c const@k) "
        rules = []
        for name in ("k", "c"):
            with pytest.raises(CompileError) as e:
                accepted(before + src.format(name))
            rules.append(e.value.rules)
        assert rules[0] == rules[1] != ()

    def test_a_bound_container_whose_expression_is_known(self):
        assert value("(real c const@3) (real d (* 2 c)) (real v (+ d 1))", "v") == 7

    def test_a_function_and_a_parameter_whose_argument_is_known(self):
        assert value("(real c const@3) (func f ((real x)) (* 2 x)) (real v (f c))", "v") == 6

    def test_a_built_in_function(self):
        assert value("(real c const@3) (real v (max c 5))", "v") == 5

    def test_a_let_name_whose_value_is_known(self):
        assert value("(real c const@3) (real v (let ((k (* 2 c))) (+ k 1)))", "v") == 7

    def test_a_foreach_name_is_known_in_each_copy(self):
        d = mtpc("(real a 1 (>= 0)) (scene s (foreach i 2 (circle @'c-{i}' (r (if (= i 0) 1 a)))))")
        assert free(d, "c-0", "r") == 1
        assert "bound" in obj(d, "c-1")["attrs"]["r"]

    def test_a_name_that_refers_to_an_object(self):
        assert value("(scene s (circle c (r 1))) (string v c.name)", "v") == "c"

    def test_a_call_whose_argument_is_an_object(self):
        assert value("(func f ((circle k)) 1) (scene s (circle c (r 1))) (real v (f c))", "v") == 1

    def test_a_free_container_is_known_only_while_drawing(self):
        assert is_bound("(real a 1) (real v (* 2 a))", "v")
        assert is_bound("(real a 1) (func f ((real x)) (* 2 x)) (real v (f a))", "v")
        assert is_bound("(real a 1) (real v (let ((k (* 2 a))) (+ k 1)))", "v")

    def test_a_font_is_known_only_while_drawing(self):
        assert is_bound("(font f (size 12)) (real|none v f.size)", "v")

    def test_a_random_call_is_known_only_while_drawing(self):
        assert is_bound("(import rand rand) (rand-seed sd 1) (real v (rand 0 1))", "v")
        assert is_bound("(import rand rand-int) (rand-seed sd 1) (int v (rand-int 1 6))", "v")

    def test_choice_and_shuffled_are_known_only_while_drawing(self):
        src = "(import rand choice shuffled) (rand-seed sd 1) "
        assert is_bound(src + "(int|none v (choice {1 2}))", "v")
        assert is_bound(src + "(list[int] v (shuffled {1 2}))", "v")

    @pytest.mark.parametrize(
        "src, expected",
        [
            ("(color k const@#'red') (real v const@k.r)", 1),
            ("(color k const@#'red') (real v const@k.g)", 0),
            ("(color k const@#'red') (real v const@k.a)", 1),
            ("(color k const@#'red') (real v k.r)", 1),
            ("(color k const@#'33669980') (real v const@k.b)", 0x99 / 255),
            ("(real v const@(. #'red' 'r'))", 1),
            ("(color k const@(light-dark #'red' #'f00c')) (real v const@k.r)", 1),
            ("(func f ((color k)) k.r) (real v (f #'red'))", 1),
            ("(string t const@'abc') (int v const@t.length)", 3),
            ("(string t const@'') (int v t.length)", 0),
            ("(string t const@'a\U0001d70b') (int v const@t.length)", 2),
        ],
    )
    def test_a_part_of_a_known_color_or_string(self, src, expected):
        assert value(src, "v") == expected

    def test_a_foreach_may_count_with_the_length_of_a_known_string(self):
        accepted("(string t const@'abc') (foreach i t.length (real @'v-{i}' i)) (real w v-2)")
