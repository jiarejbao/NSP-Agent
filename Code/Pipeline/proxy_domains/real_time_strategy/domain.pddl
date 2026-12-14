;; PROXY domain (NOT the paper's original) for arXiv:2609.18731 reproduction.
;; Built from the paper's description only: "In the domain we model gathering
;; resources, doing research and constructing buildings and units." (Table 4 caption)
;; Classical STRIPS with numeric fluents, in the style of the paper's prompt.
(define (domain real-time-strategy)
  (:requirements :strips :typing :numeric-fluents)
  (:types player unittype buildingtype - entity)

  (:predicates
    (has-building ?p - player ?b - buildingtype)
    (unit-built ?p - player ?u - unittype)
    (destroyed ?p - player ?x - (either unittype buildingtype))
    (all-buildings-built ?p - player)
  )

  (:functions
    (resources ?p - player)
    (unit-count ?p - player ?u - unittype)
    (research-level ?p - player)
    (hitpoints ?x - entity)
  )

  (:action gather
    :parameters (?p - player ?amount - amount)
    :precondition (>= 40000 (resources ?p))
    :effect (increase (resources ?p) 400)
  )

  (:action do-research
    :parameters (?p - player ?cost - amount)
    :precondition (>= (resources ?p) 500)
    :effect (and (increase (research-level ?p) 1)
                 (decrease (resources ?p) 500))
  )

  (:action build-unit
    :parameters (?p - player ?u - unittype ?cost - amount)
    :precondition (>= (resources ?p) 150)
    :effect (and (increase (unit-count ?p ?u) 1)
                 (unit-built ?p ?u)
                 (decrease (resources ?p) 150))
  )

  (:action build-building
    :parameters (?p - player ?b - buildingtype ?cost - amount)
    :precondition (>= (resources ?p) 400)
    :effect (and (has-building ?p ?b)
                 (decrease (resources ?p) 400))
  )

  (:action destroy-unit
    :parameters (?attacker - player ?defender - player ?u - unittype)
    :precondition (and (> (unit-count ?defender ?u) 0)
                       (> (research-level ?attacker) 0))
    :effect (and (decrease (unit-count ?defender ?u) 1)
                 (destroyed ?defender ?u))
  )

  (:action destroy-building
    :parameters (?attacker - player ?defender - player ?b - buildingtype)
    :precondition (has-building ?defender ?b)
    :effect (destroyed ?defender ?b)
  )
)
