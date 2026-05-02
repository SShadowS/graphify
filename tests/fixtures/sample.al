namespace MyApp.Sales;

using System.Utilities;
using MyApp.Common;

codeunit 50100 "Sales Helper"
{
    var
        Helper: Codeunit "Math Helper";
        Cust: Record Customer;

    procedure CalculateTotal(Amount: Decimal): Decimal
    begin
        exit(Helper.Compute(Amount) + DoExtra());
    end;

    local procedure DoExtra(): Decimal
    begin
        exit(0);
    end;

    trigger OnRun()
    begin
        CalculateTotal(100);
    end;
}

table 50100 "My Table"
{
    fields
    {
        field(1; "No."; Code[20]) { }
    }
}

tableextension 50101 "Customer Ext" extends Customer
{
    fields
    {
        field(50100; "My Field"; Text[50]) { }
    }
}

interface "IFoo"
{
    procedure Bar();
}

enum 50100 "My Enum"
{
    value(0; First) { }
    value(1; Second) { }
}

codeunit 50101 "Sales Publisher"
{
    [BusinessEvent(false)]
    procedure OnSomethingHappened(Param: Integer)
    begin
    end;

    [IntegrationEvent(false, false)]
    local procedure OnBeforeFoo(var Sender: Record Customer; var Handled: Boolean)
    begin
    end;
}

codeunit 50102 "Sales Subscriber"
{
    [EventSubscriber(ObjectType::Codeunit, Codeunit::"Sales-Post", 'OnAfterPostSalesDoc', '', false, false)]
    local procedure OnAfterPostSales(var SalesHeader: Record "Sales Header")
    begin
    end;

    [EventSubscriber(ObjectType::Codeunit, Codeunit::"Sales Publisher", 'OnSomethingHappened', '', false, false)]
    local procedure SubLocal(Param: Integer)
    begin
    end;
}
