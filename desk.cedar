permit(principal is Caretaker,
       action in [Action::"ReadInbox", Action::"Decide"],
       resource is Shelter)
when { principal.shelter == resource };
