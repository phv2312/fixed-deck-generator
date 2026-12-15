# pictures

[← All families](README.md)

a slide around one picture, such as an architecture diagram or a mockup.

| slide | preview & description | parameters |
|---|---|---|
| `figure` | <a href="images/pictures/figure.png"><img src="images/pictures/figure.png" alt="figure slide preview" width="480" loading="lazy"></a><br>Use this slide for one picture made by create_diagram or create_mockup: an architecture, a topology, a free-form diagram or a screen mockup. The picture carries its own labels. Use a diagram kind when the structure is a flow, a matrix, a funnel or a breakdown. | `title` (string, required): Slide headline. State the point of the slide as a short sentence, not a topic.<br>`takeaway` (string, required): One sentence at the foot of the slide: what the audience should remember from it. It must follow from the body and name a concrete fact, not repeat the title.<br>`image` (string, required): Path of the picture that create_diagram or create_mockup returned.<br>`caption` (string | None, optional, default: null): One line under the picture that says how to read it.<br>`source` (string | None, optional, default: null): Optional source line. |
