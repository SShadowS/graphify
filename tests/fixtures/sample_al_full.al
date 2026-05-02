namespace MyApp.Sales;

using System.Utilities;
using MyApp.Common;

// ── Codeunit with implements clause + all event publisher attrs ──
codeunit 50100 "Sales Helper" implements "IFoo", "IBar"
{
    Access = Internal;
    Subtype = Test;
    ObsoleteState = Pending;
    ObsoleteReason = 'Use NewSalesHelper instead';
    ObsoleteTag = '24.0';

    var
        Helper: Codeunit "Math Helper";
        Cust: Record Customer;
        DocPage: Page "Customer Card";
        MyEnum: Enum "My Enum";

    /// <summary>
    /// Calculates total with tax. NOTE: handles refund edges.
    /// </summary>
    /// <param name="Amount">Pre-tax amount</param>
    /// <returns>Total including tax</returns>
    procedure CalculateTotal(Amount: Decimal; var Sales: Record "Sales Header"): Decimal
    var
        LocalHelper: Codeunit "Math Helper";
    begin
        // NOTE: legacy formula, see #1234
        // TODO: replace once api ready
        exit(LocalHelper.Compute(Amount) + DoExtra(Amount, 0));
    end;

    [Obsolete('Use CalculateTotal instead', '24.0')]
    local procedure DoExtra(Amount: Decimal; Mode: Integer): Decimal
    begin
        exit(0);
    end;

    // Overloaded — same name, different arity
    procedure Compute(): Integer
    begin
        exit(1);
    end;

    procedure Compute(X: Integer): Integer
    begin
        exit(X);
    end;

    procedure Compute(X: Integer; Y: Integer): Integer
    begin
        exit(X + Y);
    end;

    [BusinessEvent(false)]
    procedure OnSomethingHappened(Param: Integer)
    begin
    end;

    [IntegrationEvent(false, false)]
    local procedure OnBeforeFoo(var Sender: Record Customer; var Handled: Boolean)
    begin
    end;

    [InternalEvent(false)]
    internal procedure OnInternal()
    begin
    end;

    [ExternalBusinessEvent('event-name', 'display name', 'description')]
    procedure OnExternalThing()
    begin
    end;

    trigger OnRun()
    var
        SubCu: Codeunit "Sales Subscriber";
    begin
        BindSubscription(SubCu);
        Codeunit.Run(50100);
        Page.Run(50100, Cust);
        Report.Run(50100);
        UnbindSubscription(SubCu);
    end;
}

// ── Subscriber codeunit with field-scoped subscribers and HandlerFunctions ──
codeunit 50101 "Sales Subscriber"
{
    Subtype = Test;

    [Test]
    [HandlerFunctions('MyModalHandler,MyConfirmHandler')]
    [TransactionModel(TransactionModel::AutoRollback)]
    procedure TestPostingFlow()
    begin
    end;

    [ModalPageHandler]
    procedure MyModalHandler(var Page: TestPage "Customer Card")
    begin
    end;

    [ConfirmHandler]
    procedure MyConfirmHandler(Question: Text; var Reply: Boolean)
    begin
        Reply := true;
    end;

    [EventSubscriber(ObjectType::Codeunit, Codeunit::"Sales-Post", 'OnAfterPostSalesDoc', '', false, false)]
    local procedure OnAfterPostSales(var SalesHeader: Record "Sales Header")
    begin
    end;

    [EventSubscriber(ObjectType::Table, Database::Customer, 'OnAfterValidateEvent', 'Name', false, false)]
    local procedure OnAfterValidateName(var Rec: Record Customer)
    begin
    end;

    [EventSubscriber(ObjectType::Table, Database::Customer, 'OnAfterValidateEvent', 'E-Mail', false, false)]
    local procedure OnAfterValidateEmail(var Rec: Record Customer)
    begin
    end;

    [EventSubscriber(ObjectType::Page, Page::"Customer Card", 'OnQueryClosePage', '', false, false)]
    local procedure OnCustomerCardClose()
    begin
    end;
}

// ── Table with TableRelation, FlowFields, triggers, obsolete ──
table 50100 "My Table"
{
    Access = Public;

    fields
    {
        field(1; "No."; Code[20]) { }
        field(2; "Customer No."; Code[20])
        {
            TableRelation = Customer;
            trigger OnValidate()
            begin
            end;
        }
        field(3; "Item No."; Code[20])
        {
            TableRelation = IF (Type = CONST(Item)) Item ELSE IF (Type = CONST(Resource)) Resource;
        }
        field(4; "Outstanding Amount"; Decimal)
        {
            FieldClass = FlowField;
            CalcFormula = Sum("Sales Line"."Amount" WHERE("Document Type"=CONST(Order),"Document No."=FIELD("No.")));
        }
        field(7; "Last Sales Order"; Code[20])
        {
            FieldClass = FlowField;
            CalcFormula = Lookup("Sales Header"."No." WHERE("Sell-to Customer No."=FIELD("Customer No.")));
        }
        field(5; "Has Open Orders"; Boolean)
        {
            FieldClass = FlowField;
            CalcFormula = Exist("Sales Header" WHERE("Sell-to Customer No."=FIELD("Customer No.")));
        }
        field(6; "Status"; Enum "My Enum") { }
        field(99; "Old Field"; Text[50])
        {
            ObsoleteState = Removed;
            ObsoleteReason = 'Replaced by Status';
            ObsoleteTag = '23.0';
        }
    }

    keys
    {
        key(PK; "No.") { Clustered = true; }
    }

    trigger OnInsert()
    begin
    end;

    trigger OnModify()
    begin
    end;
}

// ── Table extension ──
tableextension 50101 "Customer Ext" extends Customer
{
    fields
    {
        field(50100; "My Field"; Text[50])
        {
            TableRelation = "My Table";
        }
    }
}

// ── Page binding to table with subform and actions ──
page 50100 "Sales Doc Card"
{
    PageType = Card;
    SourceTable = "My Table";
    UsageCategory = Documents;
    ApplicationArea = All;

    layout
    {
        area(content)
        {
            group(General)
            {
                field("No."; Rec."No.") { ApplicationArea = All; }
                field("Customer No."; Rec."Customer No.") { }
            }
            part("Lines"; "Sales Lines Subform")
            {
                ApplicationArea = All;
                SubPageLink = "Document No." = FIELD("No.");
            }
        }
    }

    actions
    {
        area(processing)
        {
            group("&Actions")
            {
                action("Post")
                {
                    ApplicationArea = All;
                    RunObject = Codeunit "Sales-Post";
                    trigger OnAction()
                    begin
                    end;
                }
                action("Show Customer")
                {
                    RunObject = Page "Customer Card";
                    RunPageLink = "No." = FIELD("Customer No.");
                }
            }
        }
    }

    trigger OnQueryClosePage(CloseAction: Action): Boolean
    begin
        exit(true);
    end;
}

// ── Page extension ──
pageextension 50101 "Customer Card Ext" extends "Customer Card"
{
    layout
    {
        addafter("Name")
        {
            field("My Field"; Rec."My Field") { ApplicationArea = All; }
        }
    }
}

// ── Table with CardPageID etc. ──
table 50101 "Card-Pointing Table"
{
    LookupPageID = "Customer List";
    DrillDownPageID = "Customer List";
    fields
    {
        field(1; "PK"; Integer) { }
    }
}

// ── Report with dataitems and columns ──
report 50100 "Sales Report"
{
    UsageCategory = ReportsAndAnalysis;
    ApplicationArea = All;

    dataset
    {
        dataitem(CustomerData; Customer)
        {
            DataItemTableView = SORTING("No.");
            column(CustNo; "No.") { }
            column(CustName; Name) { }

            dataitem(SalesLines; "Sales Line")
            {
                DataItemLink = "Sell-to Customer No." = FIELD("No.");
                column(LineNo; "Line No.") { }
            }
        }
    }

    rendering
    {
        layout("DefaultLayout")
        {
            Type = RDLC;
            LayoutFile = './Reports/Sales.rdlc';
        }
    }
}

// ── Query ──
query 50100 "My Query"
{
    elements
    {
        dataitem(Cust; Customer)
        {
            column(CustNo; "No.") { }
            dataitem(Lines; "Sales Line")
            {
                DataItemLink = "Sell-to Customer No." = Cust."No.";
                column(LineAmount; "Line Amount") { Method = Sum; }
            }
        }
    }
}

// ── XmlPort ──
xmlport 50100 "Customer Export"
{
    schema
    {
        textelement(Root)
        {
            tableelement(Cust; Customer)
            {
                fieldelement(No; Cust."No.") { }
                fieldelement(Name; Cust.Name) { }
            }
        }
    }
}

// ── Interface ──
interface "IFoo"
{
    procedure Bar(Input: Integer): Integer;
    procedure Baz();
}

// ── Enum and enum extension ──
enum 50100 "My Enum"
{
    Extensible = true;
    value(0; First) { Caption = 'First'; }
    value(1; Second) { Caption = 'Second'; }
    value(2; Third)
    {
        Caption = 'Third';
        ObsoleteState = Pending;
        ObsoleteReason = 'Use Fourth';
    }
}

enumextension 50101 "My Enum Ext" extends "My Enum"
{
    value(10; Fourth) { Caption = 'Fourth'; }
    value(11; Fifth) { Caption = 'Fifth'; }
}

// ── Permission set ──
permissionset 50100 "My Perms"
{
    Assignable = true;
    Caption = 'My Perms';
    IncludedPermissionSets = "D365 BASIC", "Edit Customers";
    Permissions =
        tabledata Customer = RIMD,
        tabledata "Sales Line" = R,
        codeunit "Sales-Post" = X,
        page "Customer Card" = X,
        report "Sales Report" = X;
}

// ── Permission set extension ──
permissionsetextension 50101 "Perms Ext" extends "My Perms"
{
    Permissions = tabledata "My Table" = RIMD;
}

// ── Profile ──
profile "My Profile"
{
    Caption = 'My Profile';
    RoleCenter = "Customer Role Center";
    Customizations = "My Customization 1", "My Customization 2";
}

// ── Entitlement ──
entitlement "My Entitlement"
{
    Type = Role;
    RoleType = Local;
    Permissions =
        tabledata Customer = R,
        codeunit "Sales-Post" = X;
}

// ── ControlAddin ──
controladdin "MyAddin"
{
    Scripts = './Scripts/main.js', 'https://cdn.example/lib.js';
    StyleSheets = './Styles/main.css';
    StartupScript = './Scripts/start.js';
    RecreateScript = './Scripts/recreate.js';
    RefreshScript = './Scripts/refresh.js';
}

// ── Preprocessor ──
codeunit 50102 "Versioned"
{
    procedure DoIt()
    begin
#if BC23
        DoNew();
#elif BC18
        DoMid();
#else
        DoOld();
#endif
    end;

    local procedure DoNew() begin end;
    local procedure DoMid() begin end;
    local procedure DoOld() begin end;
}
