;; PROXY domain (NOT the paper's original) for arXiv:2609.18731 reproduction.
;; Built from the paper's description only: "In the domain we model the weapons,
;; the amount of ammunition and health of the player and bots." (Table 2 caption)
;; Classical STRIPS with numeric fluents, in the style of the paper's prompt.
(define (domain first-person-shooter)
  (:requirements :strips :typing :numeric-fluents)
  (:types player bot weapon magazine healthkit location - entity)

  (:predicates
    (in-inventory ?p - player ?w - weapon)
    (weapon-at ?w - weapon ?l - location)
    (healthkit-at ?h - healthkit ?l - location)
    (has-healthkit ?p - player ?h - healthkit)
    (at ?c - (either player bot) ?l - location)
    (alive ?b - bot)
    (health-full ?c - entity)
    (aiming ?p - player ?b - bot)
  )

  (:functions
    (total-ammo ?w - weapon)
    (magazine-ammo ?m - magazine)
    (health ?c - entity)
  )

  (:action pick-up-weapon
    :parameters (?p - player ?w - weapon ?l - location)
    :precondition (and (at ?p ?l) (weapon-at ?w ?l))
    :effect (and (in-inventory ?p ?w) (not (weapon-at ?w ?l)))
  )

  (:action pick-up-healthkit
    :parameters (?p - player ?h - healthkit ?l - location)
    :precondition (and (at ?p ?l) (healthkit-at ?h ?l))
    :effect (and (has-healthkit ?p ?h) (not (healthkit-at ?h ?l)))
  )

  (:action use-healthkit
    :parameters (?p - player ?h - healthkit)
    :precondition (and (has-healthkit ?p ?h) (not (health-full ?p)))
    :effect (and (health-full ?p)
                 (assign (health ?p) 100)
                 (not (has-healthkit ?p ?h)))
  )

  (:action aim
    :parameters (?p - player ?w - weapon ?b - bot)
    :precondition (and (in-inventory ?p ?w) (alive ?b))
    :effect (aiming ?p ?b)
  )

  (:action fire
    :parameters (?p - player ?w - weapon)
    :precondition (and (in-inventory ?p ?w) (> (total-ammo ?w) 0))
    :effect (decrease (total-ammo ?w) 1)
  )

  (:action shoot-bot
    :parameters (?p - player ?w - weapon ?b - bot ?dmg - damage)
    :precondition (and (in-inventory ?p ?w) (aiming ?p ?b) (alive ?b)
                       (>= (total-ammo ?w) 1))
    :effect (and (decrease (total-ammo ?w) 1)
                 (decrease (health ?b) 20)
                 (when (< (health ?b) 1) (not (alive ?b))))
  )

  (:action reload
    :parameters (?p - player ?w - weapon ?m - magazine)
    :precondition (and (in-inventory ?p ?w)
                       (>= (magazine-ammo ?m) 1))
    :effect (and (increase (total-ammo ?w) (magazine-ammo ?m))
                 (assign (magazine-ammo ?m) 0))
  )
)
