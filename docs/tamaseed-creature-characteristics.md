# Tamaseed/Creature zone-dependent characteristics

## Official source

- Official Q&A 49937: https://dm.takaratomy.co.jp/rule/qa/49937/

The official answer confirms that a Tamaseed/Creature has both card types outside the battle zone. In the battle zone, it is not treated as a Creature unless its particular condition is met. The official example is 《漆黒の深淵 ジャシン帝》, which is treated only as a Tamaseed below the stated count and as both types when its controller has at least four Darkness Creatures and Darkness Tamaseeds.

## Implemented behavior

- Outside the battle zone, the projection preserves both printed types.
- In the battle zone, the Tamaseed type remains; the Creature type is included only when the condition has been verified as met.
- The 《漆黒の深淵 ジャシン帝》 example evaluator counts the controller's Darkness Creatures and Darkness Tamaseeds on the battle zone.
- Each physical element is counted once, including an element whose characteristics contain both types.
- Missing or unverified board characteristics stop evaluation with UNKNOWN.

## Boundary

The module is specific to the Q&A 49937 example. It does not infer arbitrary card-specific conditions from card text, nor does it replace a complete continuous-effect/layer engine. Callers must provide verified board snapshots and the correct controller/zone identities.


## Static-effect integration

`project_tamaseed_static_characteristics` first resolves the card's effective
 type set for its current zone and verified card-specific condition, then passes
 that snapshot to the shared static-characteristic projector. This means a
 continuous effect that requires the Creature type does not apply while the
 Tamaseed/Creature is only a Tamaseed, and can apply once the verified condition
 makes it a Creature.

The integration still requires the caller to supply verified board facts,
effect predicates, source zones, and modifier values. It does not parse card
text, infer conditions for arbitrary cards, or update the mutable game state.
