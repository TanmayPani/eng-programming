"""Hero animation: the call tree of a recursive assembly roll-up (module 08)."""
from manim import DOWN, UP, Create, FadeIn, Line, Scene, Text, VGroup, RoundedRectangle


class RecursionTree(Scene):
    def construct(self):
        def node(label):
            box = RoundedRectangle(corner_radius=0.15, width=2.4, height=0.7)
            return VGroup(box, Text(label, font_size=24))

        root = node("mass(Assy)").to_edge(UP)
        subs = VGroup(node("mass(Frame)"), node("mass(Motor)"), node("mass(Bolt×8)")).arrange(buff=0.6)
        subs.next_to(root, DOWN, buff=1.2)
        leaves = VGroup(node("mass(Tube)"), node("mass(Plate)")).arrange(buff=0.6)
        leaves.next_to(subs[0], DOWN, buff=1.2)

        self.play(FadeIn(root))
        for s in subs:
            self.play(Create(Line(root.get_bottom(), s.get_top())), FadeIn(s), run_time=0.5)
        for leaf in leaves:
            self.play(Create(Line(subs[0].get_bottom(), leaf.get_top())), FadeIn(leaf), run_time=0.5)
        self.wait()
