# Area Catalog v1

## university

**Canonical slug:** `university`  
**User-facing title:** `Университет`

Scope:

- university courses;
- exams and tests;
- coursework;
- university administration;
- projects directly related to university study.

## work

**Canonical slug:** `work`  
**User-facing title:** `Работа`

Scope:

- primary paid work;
- work projects;
- work obligations;
- career tasks directly tied to current employment.

## events

**Canonical slug:** `events`  
**User-facing title:** `Встречи и события`

Scope:

- meetings;
- events;
- conferences;
- parties;
- talks;
- anything that requires preparation, participation, or follow-up.

Calendar does not replace this Area.

The Area stores context, preparation, Tickets, and Projects. Calendar stores concrete time commitments.

## hobbies

**Canonical slug:** `hobbies`  
**User-facing title:** `Хобби`

A broad Area for interests, including:

- sport;
- games;
- creative activities;
- hobby-related travel;
- learning for personal interest;
- recurring or project-based hobbies.

Example:

```text
Hobbies
├── Project: Подготовиться к падел-турниру
└── Ticket: Забронировать корт на пятницу
```

## side-hustle

**Canonical slug:** `side-hustle`  
**User-facing title:** `Side Hustle`

Scope:

- hackathons;
- competitions;
- pet projects;
- freelance work;
- experiments;
- potential business ideas;
- projects where deadlines and opportunities must be monitored.

## Rule for adding a new Area

Create a new Area only if:

1. it is a persistent sphere of responsibility;
2. it will contain multiple independent Projects/Tickets;
3. existing Areas are a poor semantic fit.

Do not create an Area for a single Project.
