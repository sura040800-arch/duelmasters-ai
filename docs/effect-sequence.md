# Ordered effect-resolution sequence

Based on Comprehensive Game Rules Ver.1.54:

- 110.3a-b distinguishes spell abilities and triggered abilities.
- 302.2 requires a spell's instructions to be processed in written order.
- 606.2 says that when an effect asks for something impossible, only the possible part is performed.

`EffectResolutionSequence` is a control-flow primitive. The caller supplies the number of instructions and confirms each instruction's interpretation and completion in order. The module does not parse card text or execute effects. If the caller cannot verify an instruction or its possible parts, the sequence does not advance.

Triggered abilities observed during the current effect can be recorded as deferred IDs. They cannot be taken for resolution until the current sequence is complete. The caller must then pass them to the separate trigger queue and apply the full official ordering rules. This module does not detect triggers or determine their controllers/order.
