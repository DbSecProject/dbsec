"""Stand-in window for roles whose screens other team members will build."""

from tkinter import ttk


def show(root, session, on_logout):
    root.title(f"SRMS - {session['role']}")
    root.geometry("640x400")

    outer = ttk.Frame(root)
    outer.pack(fill="both", expand=True)

    header = ttk.Frame(outer, style="Header.TFrame", padding=(18, 12))
    header.pack(fill="x")

    brand = ttk.Frame(header, style="Header.TFrame")
    brand.pack(side="left")
    ttk.Label(brand, text="SRMS", style="HeaderTitle.TLabel").pack(side="left")
    ttk.Label(
        brand, text=f"{session['role']} workspace", style="HeaderMuted.TLabel"
    ).pack(side="left", padx=(10, 0))

    ttk.Button(header, text="Logout", style="Header.TButton", command=on_logout).pack(
        side="right"
    )
    ttk.Label(
        header,
        text=(
            f"Logged in as {session['username']} "
            f"({session['role']}, clearance {session['clearance']})"
        ),
        style="HeaderMuted.TLabel",
    ).pack(side="right", padx=(0, 14))

    content = ttk.Frame(outer, padding=16)
    content.pack(fill="both", expand=True)

    card = ttk.Frame(content, style="Card.TFrame", padding=(48, 36))
    card.place(relx=0.5, rely=0.5, anchor="center")

    ttk.Label(
        card, text=f"{session['role']} screen", style="CardTitle.TLabel"
    ).pack()
    ttk.Label(
        card,
        text=f"This screen for {session['role']} is not built yet.",
        style="CardSubtitle.TLabel",
    ).pack(pady=(10, 0))
